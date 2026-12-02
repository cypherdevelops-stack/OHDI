from django.db import transaction
from django.core.files.uploadedfile import SimpleUploadedFile
from django.conf import settings
from django.utils import timezone
from .models import FacilitySubmission, FacilityDataValue, ImportJob, Indicator, ReportingPeriod
from .importers import read_upload
from .exceptions import SubmissionImportError
from .validation import blocking_issues, validate_values
from quality.services import assess_submission
from audit.services import record_event


def enqueue_import_job(*, user, facility, year, month, upload, notes=""):
    if not facility.is_active:
        raise SubmissionImportError("This facility is inactive and cannot submit data.")
    period, _ = ReportingPeriod.get_or_create_month(year, month)
    if not period.is_open:
        raise SubmissionImportError("This reporting period is closed.")
    return ImportJob.objects.create(
        source_file=upload,
        original_filename=upload.name[:255],
        facility=facility,
        year=year,
        month=month,
        notes=notes,
        created_by=user,
    )


def _claim_import_job(job_id=None):
    with transaction.atomic():
        jobs = ImportJob.objects.select_for_update().filter(status=ImportJob.Status.QUEUED)
        if job_id is not None:
            jobs = jobs.filter(pk=job_id)
        job = jobs.order_by("queued_at").first()
        if not job:
            return None
        job.status = ImportJob.Status.RUNNING
        job.started_at = timezone.now()
        job.attempts += 1
        job.save(update_fields=["status", "started_at", "attempts", "updated_at"])
        return job


def process_import_job(job_id=None):
    job = _claim_import_job(job_id)
    if not job:
        return None
    try:
        job.source_file.open("rb")
        upload = SimpleUploadedFile(job.original_filename, job.source_file.read())
        submission, assessment = import_facility_submission(
            user=job.created_by,
            facility=job.facility,
            year=job.year,
            month=job.month,
            upload=upload,
            notes=job.notes,
        )
        job.status = ImportJob.Status.SUCCEEDED
        job.submission = submission
        job.rows_processed = submission.values.count()
        job.finished_at = timezone.now()
        job.error_message = ""
        job.save(update_fields=["status", "submission", "rows_processed", "finished_at", "error_message", "updated_at"])
        record_event(user=job.created_by, action="IMPORT_JOB_SUCCEEDED", obj=job, summary=f"Asynchronous import job {job.pk} completed.", metadata={"submission_id": submission.pk, "rows": job.rows_processed, "quality_score": str(assessment.overall_score) if assessment.overall_score is not None else None})
    except Exception as exc:
        job.status = ImportJob.Status.FAILED
        job.error_message = str(exc)
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
        record_event(user=job.created_by, action="IMPORT_JOB_FAILED", obj=job, summary=f"Asynchronous import job {job.pk} failed.", metadata={"error": str(exc), "attempt": job.attempts})
    finally:
        if getattr(job.source_file, "closed", False) is False:
            job.source_file.close()
    return job


def retry_import_job(*, job_id, user):
    with transaction.atomic():
        job = ImportJob.objects.select_for_update().get(pk=job_id)
        if job.status != ImportJob.Status.FAILED:
            raise SubmissionImportError("Only failed import jobs can be retried.")
        if job.attempts >= settings.IMPORT_JOB_MAX_ATTEMPTS:
            raise SubmissionImportError(f"This job has reached the maximum retry limit of {settings.IMPORT_JOB_MAX_ATTEMPTS}.")
        job.status = ImportJob.Status.QUEUED
        job.error_message = ""
        job.started_at = None
        job.finished_at = None
        job.save(update_fields=["status", "error_message", "started_at", "finished_at", "updated_at"])
        record_event(user=user, action="IMPORT_JOB_REQUEUED", obj=job, summary=f"Import job {job.pk} was requeued for retry.", metadata={"attempt": job.attempts + 1})
        return job

@transaction.atomic
def import_facility_submission(*, user, facility, year, month, upload, notes=""):
    if not facility.is_active:
        raise SubmissionImportError("This facility is inactive and cannot submit data.")
    period, _ = ReportingPeriod.get_or_create_month(year, month)
    if not period.is_open:
        raise SubmissionImportError("This reporting period is closed.")
    current = FacilitySubmission.objects.select_for_update().filter(facility=facility, period=period, is_current=True).first()
    if current and current.status != FacilitySubmission.Status.REJECTED:
        raise SubmissionImportError("A submission already exists for this facility and reporting month. Only a rejected submission can be resubmitted.")
    rows = read_upload(upload)
    indicator_map = {item.code: item for item in Indicator.objects.filter(is_active=True, code__in=[r["indicator_code"] for r in rows])}
    unknown = sorted({r["indicator_code"] for r in rows} - set(indicator_map))
    if unknown:
        raise SubmissionImportError("Unknown or inactive indicator code(s): " + ", ".join(unknown))
    values_by_code = {row["indicator_code"]: row["value"] for row in rows}
    validation_issues = validate_values(values_by_code, indicators=indicator_map.values())
    errors = blocking_issues(validation_issues)
    if errors:
        detail = "\n".join(f"{issue['code']}: {issue['message']}" for issue in errors[:30])
        raise SubmissionImportError("Configurable validation failed:\n" + detail)
    version = current.version + 1 if current else 1
    if current:
        current.is_current = False
        current.save(update_fields=["is_current", "updated_at"])
    submission = FacilitySubmission.objects.create(
        facility=facility, period=period, created_by=user,
        status=FacilitySubmission.Status.SUBMITTED, submitted_at=timezone.now(),
        source_filename=upload.name[:255], notes=notes, version=version,
        supersedes=current,
    )
    FacilityDataValue.objects.bulk_create([
        FacilityDataValue(submission=submission, indicator=indicator_map[row["indicator_code"]], value=row["value"], notes=row["notes"])
        for row in rows
    ])
    assessment = assess_submission(submission, checked_by=user)
    record_event(user=user, action="SUBMISSION_RESUBMITTED" if current else "SUBMISSION_IMPORTED", obj=submission, summary=f"Imported submission version {version} for {facility.code} ({period}).", metadata={"filename": upload.name, "row_count": len(rows), "quality_score": str(assessment.overall_score) if assessment.overall_score is not None else None, "version": version, "supersedes_id": current.pk if current else None})
    return submission, assessment


@transaction.atomic
def review_submission(*, reviewer, submission, decision, review_notes=""):
    submission = FacilitySubmission.objects.select_for_update().get(pk=submission.pk)
    if submission.status != FacilitySubmission.Status.SUBMITTED:
        raise SubmissionImportError("Only submitted records can be approved or rejected.")
    if decision == FacilitySubmission.Status.REJECTED and not review_notes.strip():
        raise SubmissionImportError("A rejection reason is required.")
    if decision not in {FacilitySubmission.Status.APPROVED, FacilitySubmission.Status.REJECTED}:
        raise SubmissionImportError("Unsupported review decision.")
    submission.status = decision
    submission.reviewed_by = reviewer
    submission.reviewed_at = timezone.now()
    submission.review_notes = review_notes.strip()
    submission.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"])
    action = "SUBMISSION_APPROVED" if decision == FacilitySubmission.Status.APPROVED else "SUBMISSION_REJECTED"
    record_event(user=reviewer, action=action, obj=submission, summary=f"{submission} was {decision.lower()}.", metadata={"review_notes": submission.review_notes, "version": submission.version})
    from quality.anomaly_detector import scan_anomalies
    scan_anomalies(submission=submission)
    return submission
