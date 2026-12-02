from decimal import Decimal
from django.utils import timezone
from .models import QualityAssessment
from data_management.models import Indicator, ValidationRule
from data_management.validation import validate_values


def assess_submission(submission, checked_by=None):
    values = list(submission.values.select_related("indicator"))
    by_code = {v.indicator.code: v for v in values}
    required_codes = list(Indicator.objects.filter(is_active=True, is_required=True).values_list("code", flat=True))
    required_present = sum(1 for code in required_codes if code in by_code)
    completeness = (required_present / len(required_codes) * 100) if required_codes else 100.0

    valid_count = 0
    for item in values:
        ind = item.indicator
        if ind.minimum_value <= item.value <= ind.maximum_value:
            valid_count += 1
    validity = (valid_count / len(values) * 100) if values else 0.0
    issues = []
    indicator_list = [item.indicator for item in values]
    configured_issues = validate_values({item.indicator.code: item.value for item in values}, indicators=indicator_list)
    issues.extend(configured_issues)
    has_configured_comparisons = any(
        rule.rule_type == ValidationRule.RuleType.COMPARE
        for indicator in indicator_list
        for rule in indicator.validation_rules.filter(is_active=True)
    )
    configured_consistency_issues = [issue for issue in configured_issues if issue["dimension"] == "consistency"]
    if has_configured_comparisons:
        consistency = 0.0 if configured_consistency_issues else 100.0
    elif {"OPD_TOTAL", "OPD_MALE", "OPD_FEMALE"}.issubset(by_code):
        total = by_code["OPD_TOTAL"].value
        disaggregated = by_code["OPD_MALE"].value + by_code["OPD_FEMALE"].value
        if disaggregated > total:
            issues.append({"dimension": "consistency", "severity": "error", "code": "OPD_DISAGGREGATION", "message": "OPD male + female visits exceed the reported OPD total."})
            consistency = 0.0
        else:
            consistency = 100.0
    else:
        consistency = None
    today = timezone.localdate()
    submitted_date = timezone.localtime(submission.submitted_at).date()
    timeliness = 100.0 if submitted_date <= submission.period.due_date else 0.0
    uniqueness = 100.0  # Duplicate codes are rejected during import and guarded by a DB constraint.
    dimensions = {
        "completeness": {"score": round(completeness, 2), "status": "assessed", "note": f"{required_present} of {len(required_codes)} required indicators supplied."},
        "validity": {"score": round(validity, 2), "status": "assessed", "note": f"{valid_count} of {len(values)} supplied values are within configured bounds."},
        "consistency": {"score": round(consistency, 2) if consistency is not None else None, "status": "assessed" if consistency is not None else "not_assessed", "note": "OPD total compared with male and female disaggregation where all are present."},
        "timeliness": {"score": round(timeliness, 2), "status": "assessed", "note": f"Due date: {submission.period.due_date.isoformat()}."},
        "uniqueness": {"score": round(uniqueness, 2), "status": "assessed", "note": "Import and database constraints prevent duplicate indicator codes in a submission."},
        "accuracy": {"score": None, "status": "not_assessed", "note": "Requires reconciliation against source registers or an authorised source system."},
    }
    measurable = [part["score"] for part in dimensions.values() if part["score"] is not None]
    overall = round(sum(measurable) / len(measurable), 2) if measurable else None
    assessment, _ = QualityAssessment.objects.update_or_create(
        submission=submission,
        defaults={"overall_score": Decimal(str(overall)) if overall is not None else None, "dimensions": dimensions, "issues": issues, "checked_by": checked_by},
    )
    # Keep anomaly intelligence attached to the same import/review lifecycle as quality scoring.
    from .anomaly_detector import scan_anomalies
    scan_anomalies(submission=submission)
    return assessment
