import csv
from decimal import Decimal
from io import StringIO

from django.utils import timezone

from audit.services import record_event
from data_management.models import FacilitySubmission

from .models import IntegrationEndpoint, IntegrationMapping, IntegrationRun


class IntegrationAdapterError(ValueError):
    pass


def validate_submission_mapping(endpoint, submission):
    mappings = list(endpoint.mappings.filter(is_active=True).select_related("indicator"))
    by_indicator = {mapping.indicator_id: mapping for mapping in mappings}
    missing = [item.indicator.code for item in submission.values.select_related("indicator") if item.indicator_id not in by_indicator]
    required_missing = [mapping.external_code for mapping in mappings if mapping.is_required and not submission.values.filter(indicator=mapping.indicator).exists()]
    errors = []
    if missing:
        errors.append("No active external mapping exists for: " + ", ".join(sorted(missing)))
    if required_missing:
        errors.append("Required mapped indicators are missing from the submission: " + ", ".join(sorted(required_missing)))
    return errors


def _transform(value, mapping):
    if mapping.transform_type == IntegrationMapping.TransformType.SCALE:
        return value * mapping.scale
    if mapping.transform_type == IntegrationMapping.TransformType.OFFSET:
        return value + mapping.offset
    if mapping.transform_type == IntegrationMapping.TransformType.SCALE_OFFSET:
        return (value * mapping.scale) + mapping.offset
    return value


def export_submission_csv(*, endpoint, submission, user):
    if endpoint.system_type != IntegrationEndpoint.SystemType.CSV:
        raise IntegrationAdapterError("The working adapter currently supports CSV exchange. Configure DHIS2, FHIR, REST or SFTP endpoints and mappings before enabling their connector.")
    if not endpoint.is_active or not endpoint.is_authorized:
        raise IntegrationAdapterError("This integration must be active and authorised before export.")
    if submission.status != FacilitySubmission.Status.APPROVED:
        raise IntegrationAdapterError("Only approved submissions can be exported to an external system.")
    errors = validate_submission_mapping(endpoint, submission)
    run = IntegrationRun.objects.create(endpoint=endpoint, submission=submission, run_type=IntegrationRun.RunType.EXPORT, initiated_by=user)
    if errors:
        run.status = IntegrationRun.Status.FAILED
        run.records_failed = len(errors)
        run.error_summary = "\n".join(errors)
        run.completed_at = timezone.now()
        run.save(update_fields=["status", "records_failed", "error_summary", "completed_at"])
        raise IntegrationAdapterError("Mapping validation failed:\n" + "\n".join(errors))

    mapping_by_indicator = {mapping.indicator_id: mapping for mapping in endpoint.mappings.filter(is_active=True).select_related("indicator")}
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=["external_code", "external_name", "value", "unit", "facility_code", "reporting_period", "submission_version"])
    writer.writeheader()
    values = list(submission.values.select_related("indicator"))
    for item in values:
        mapping = mapping_by_indicator[item.indicator_id]
        writer.writerow({
            "external_code": mapping.external_code,
            "external_name": mapping.external_name or item.indicator.name,
            "value": str(_transform(item.value, mapping)),
            "unit": mapping.external_unit or item.indicator.unit,
            "facility_code": submission.facility.code,
            "reporting_period": f"{submission.period.year:04d}-{submission.period.month:02d}",
            "submission_version": submission.version,
        })
    filename = f"{endpoint.name.replace(' ', '_').lower()}_{submission.facility.code}_{submission.period.year}_{submission.period.month:02d}_v{submission.version}.csv"
    run.status = IntegrationRun.Status.SUCCEEDED
    run.records_processed = len(values)
    run.completed_at = timezone.now()
    run.artifact_name = filename
    run.metadata = {"mapping_count": len(mapping_by_indicator), "adapter": "csv"}
    run.save(update_fields=["status", "records_processed", "completed_at", "artifact_name", "metadata"])
    endpoint.last_sync_at = timezone.now()
    endpoint.save(update_fields=["last_sync_at", "updated_at"])
    record_event(user=user, action="INTEGRATION_EXPORT", obj=endpoint, summary=f"Exported approved submission {submission} through {endpoint.name}.", metadata={"submission_id": submission.pk, "run_id": run.pk, "records": len(values), "artifact": filename})
    return output.getvalue(), filename, run
