from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_event
from facilities.access import can_access_facility, facilities_for_user
from quality.services import assess_submission

from .exceptions import SubmissionImportError
from .forms import SubmissionUploadForm
from .models import FacilitySubmission, ImportJob
from .services import enqueue_import_job, retry_import_job, review_submission
from .workflow_forms import RejectionForm


@login_required
def submission_list(request):
    qs = FacilitySubmission.objects.filter(
        facility__in=facilities_for_user(request.user),
    ).select_related("facility", "facility__sub_county", "period", "created_by")
    show_history = request.GET.get("history") == "1"
    if not show_history:
        qs = qs.filter(is_current=True)
    status = request.GET.get("status", "")
    if status in dict(FacilitySubmission.Status.choices):
        qs = qs.filter(status=status)
    return render(request, "submissions/list.html", {
        "submissions": qs[:200],
        "status_filter": status,
        "status_choices": FacilitySubmission.Status.choices,
        "show_history": show_history,
    })


@login_required
def submission_import(request):
    if not request.user.can_submit_data:
        raise PermissionDenied("Your account is not permitted to submit health data.")
    form = SubmissionUploadForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            month = form.cleaned_data["reporting_month"]
            parsed = datetime.strptime(month, "%Y-%m")
            job = enqueue_import_job(
                user=request.user,
                facility=form.cleaned_data["facility"],
                year=parsed.year,
                month=parsed.month,
                upload=form.cleaned_data["data_file"],
                notes=form.cleaned_data["notes"],
            )
            messages.success(request, f"Import queued as job {job.pk}. A worker will process it asynchronously.")
            return redirect("submissions:job_detail", pk=job.pk)
        except (ValueError, SubmissionImportError) as exc:
            form.add_error(None, str(exc))
    return render(request, "submissions/import.html", {"form": form})


@login_required
def import_job_detail(request, pk):
    job = get_object_or_404(ImportJob.objects.select_related("facility", "created_by", "submission"), pk=pk)
    if not request.user.is_staff and not can_access_facility(request.user, job.facility):
        raise PermissionDenied
    if request.method == "POST" and request.POST.get("action") == "retry":
        if not request.user.is_staff and not request.user.can_submit_data:
            raise PermissionDenied
        try:
            retry_import_job(job_id=job.pk, user=request.user)
            messages.success(request, "The failed import job was requeued.")
        except SubmissionImportError as exc:
            messages.error(request, str(exc))
        return redirect("submissions:job_detail", pk=pk)
    return render(request, "submissions/import_job_detail.html", {"job": job})


@login_required
def submission_detail(request, pk):
    submission = get_object_or_404(
        FacilitySubmission.objects.select_related("facility", "period", "quality_assessment", "reviewed_by", "supersedes"),
        pk=pk,
    )
    if not can_access_facility(request.user, submission.facility):
        raise PermissionDenied

    rejection_form = RejectionForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "recheck":
            assessment = assess_submission(submission, checked_by=request.user)
            record_event(user=request.user, action="QUALITY_RECHECKED", obj=submission, summary=f"Re-ran quality checks for {submission}.")
            messages.success(request, f"Quality assessment completed: {assessment.overall_score if assessment.overall_score is not None else 'Not available'}%.")
            return redirect("submissions:detail", pk=pk)
        if action in {"approve", "reject"}:
            if not request.user.is_staff:
                raise PermissionDenied("Only authorised reviewers can approve or reject submissions.")
            if action == "reject":
                rejection_form = RejectionForm(request.POST)
                if not rejection_form.is_valid():
                    return _render_submission_detail(request, submission, rejection_form)
                notes = rejection_form.cleaned_data["review_notes"]
            else:
                notes = ""
            try:
                decision = FacilitySubmission.Status.APPROVED if action == "approve" else FacilitySubmission.Status.REJECTED
                review_submission(reviewer=request.user, submission=submission, decision=decision, review_notes=notes)
                messages.success(request, "Submission approved successfully." if action == "approve" else "Submission rejected successfully.")
                return redirect("submissions:detail", pk=pk)
            except SubmissionImportError as exc:
                messages.error(request, str(exc))
    return _render_submission_detail(request, submission, rejection_form)


def _render_submission_detail(request, submission, rejection_form):
    versions = FacilitySubmission.objects.filter(
        facility=submission.facility,
        period=submission.period,
    ).select_related("created_by", "reviewed_by").order_by("version")
    return render(request, "submissions/detail.html", {
        "submission": submission,
        "assessment": getattr(submission, "quality_assessment", None),
        "values": submission.values.select_related("indicator"),
        "versions": versions,
        "rejection_form": rejection_form,
        "can_review": request.user.is_staff and submission.status == FacilitySubmission.Status.SUBMITTED,
        "can_resubmit": request.user.can_submit_data and submission.status == FacilitySubmission.Status.REJECTED and submission.is_current,
    })
