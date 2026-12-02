"""Deterministic, explainable anomaly detection for aggregate facility reports."""

from decimal import Decimal
from statistics import mean, pstdev

from django.db.models import Q
from django.utils import timezone

from audit.services import record_event
from data_management.models import FacilityDataValue, FacilitySubmission, Indicator
from facilities.access import facilities_for_user

from .models import AnomalyAlert


WINDOW = 6
DROP_THRESHOLD = Decimal("-40")
STOCKOUT_THRESHOLD = Decimal("7")


def _values(submission):
    return {item.indicator.code: item for item in submission.values.select_related("indicator")}


def _upsert(*, fingerprint, submission, indicator, anomaly_type, severity, baseline, observed, z_score, percent_deviation, explanation):
    alert, created = AnomalyAlert.objects.get_or_create(
        fingerprint=fingerprint,
        defaults={
            "facility": submission.facility,
            "reporting_period": submission.period,
            "submission": submission,
            "indicator": indicator,
            "severity": severity,
            "anomaly_type": anomaly_type,
            "baseline_value": baseline,
            "observed_value": observed,
            "z_score": z_score,
            "percent_deviation": percent_deviation,
            "explanation": explanation,
        },
    )
    if not created:
        alert.facility = submission.facility
        alert.reporting_period = submission.period
        alert.submission = submission
        alert.indicator = indicator
        alert.severity = severity
        alert.anomaly_type = anomaly_type
        alert.baseline_value = baseline
        alert.observed_value = observed
        alert.z_score = z_score
        alert.percent_deviation = percent_deviation
        alert.explanation = explanation
        alert.save(update_fields=["facility", "reporting_period", "submission", "indicator", "severity", "anomaly_type", "baseline_value", "observed_value", "z_score", "percent_deviation", "explanation", "updated_at"])
    return alert


def _period_reports(facility, before_period):
    return list(
        FacilitySubmission.objects.filter(facility=facility, is_current=True)
        .filter(Q(period__year__lt=before_period.year) | Q(period__year=before_period.year, period__month__lt=before_period.month))
        .select_related("period")
        .order_by("-period__year", "-period__month")[:WINDOW]
    )


def _severity(z_score=None, percent_deviation=None):
    if z_score is not None and abs(z_score) >= Decimal("3"):
        return AnomalyAlert.Severity.CRITICAL
    if percent_deviation is not None and percent_deviation <= Decimal("-60"):
        return AnomalyAlert.Severity.CRITICAL
    return AnomalyAlert.Severity.WARNING


def scan_anomalies(*, facility_queryset=None, submission=None):
    """Scan current submissions, or one imported submission, and return alerts."""
    if submission is not None:
        submissions = [FacilitySubmission.objects.select_related("facility", "period").get(pk=submission.pk)]
    else:
        facilities = facility_queryset if facility_queryset is not None else facilities_for_user_queryset()
        submissions = list(FacilitySubmission.objects.filter(facility__in=facilities, is_current=True).select_related("facility", "period"))

    alerts = []
    for current in submissions:
        current_values = _values(current)
        historical = _period_reports(current.facility, current.period)
        history_by_code = {}
        for report in historical:
            for code, value in _values(report).items():
                history_by_code.setdefault(code, []).append(value.value)

        for code, value_obj in current_values.items():
            history = history_by_code.get(code, [])[:WINDOW]
            if len(history) < 3:
                continue
            baseline = Decimal(str(mean([float(v) for v in history])))
            standard_deviation = Decimal(str(pstdev([float(v) for v in history])))
            observed = value_obj.value
            deviation = ((observed - baseline) / baseline * 100) if baseline else None
            z_score = ((observed - baseline) / standard_deviation) if standard_deviation else None
            indicator = value_obj.indicator
            if z_score is not None and abs(z_score) >= Decimal("2"):
                anomaly_type = AnomalyAlert.AnomalyType.STATISTICAL_SPIKE if observed > baseline else AnomalyAlert.AnomalyType.SUDDEN_DROP
                severity = _severity(z_score=z_score, percent_deviation=deviation)
                fingerprint = f"{anomaly_type}:{current.facility_id}:{current.period_id}:{indicator.id}"
                alerts.append(_upsert(fingerprint=fingerprint, submission=current, indicator=indicator, anomaly_type=anomaly_type, severity=severity, baseline=baseline, observed=observed, z_score=z_score, percent_deviation=deviation, explanation=f"Observed {observed:g} {indicator.unit} against a six-month mean of {baseline:.1f}; standard deviation was {standard_deviation:.1f} and the resulting z-score was {z_score:.2f} ({deviation:.1f}% deviation)."))
            elif deviation is not None and deviation <= DROP_THRESHOLD:
                fingerprint = f"{AnomalyAlert.AnomalyType.SUDDEN_DROP}:{current.facility_id}:{current.period_id}:{indicator.id}"
                alerts.append(_upsert(fingerprint=fingerprint, submission=current, indicator=indicator, anomaly_type=AnomalyAlert.AnomalyType.SUDDEN_DROP, severity=_severity(percent_deviation=deviation), baseline=baseline, observed=observed, z_score=z_score, percent_deviation=deviation, explanation=f"Observed {observed:g} {indicator.unit}, {abs(deviation):.1f}% below the six-month mean of {baseline:.1f}; this exceeds the configured {abs(DROP_THRESHOLD):.0f}% drop threshold."))

        stockout_reports = [report for report in [current] + historical[:2] if _values(report).get("ESSENTIAL_MEDICINE_STOCKOUT_DAYS") and _values(report)["ESSENTIAL_MEDICINE_STOCKOUT_DAYS"].value >= STOCKOUT_THRESHOLD]
        if len(stockout_reports) >= 3:
            item = _values(current).get("ESSENTIAL_MEDICINE_STOCKOUT_DAYS")
            if item:
                fingerprint = f"{AnomalyAlert.AnomalyType.CHRONIC_STOCKOUT}:{current.facility_id}:{current.period_id}"
                alerts.append(_upsert(fingerprint=fingerprint, submission=current, indicator=item.indicator, anomaly_type=AnomalyAlert.AnomalyType.CHRONIC_STOCKOUT, severity=AnomalyAlert.Severity.CRITICAL, baseline=STOCKOUT_THRESHOLD, observed=item.value, z_score=None, percent_deviation=None, explanation=f"Stock-out days were at least {STOCKOUT_THRESHOLD:g} for three consecutive reporting periods, including {item.value:g} days in {current.period}."))

        opd = current_values.get("OPD_TOTAL")
        male = current_values.get("OPD_MALE")
        female = current_values.get("OPD_FEMALE")
        if opd and male and female and (male.value + female.value) > opd.value * Decimal("1.05"):
            fingerprint = f"{AnomalyAlert.AnomalyType.CROSS_INDICATOR_MISMATCH}:{current.facility_id}:{current.period_id}"
            alerts.append(_upsert(fingerprint=fingerprint, submission=current, indicator=opd.indicator, anomaly_type=AnomalyAlert.AnomalyType.CROSS_INDICATOR_MISMATCH, severity=AnomalyAlert.Severity.WARNING, baseline=opd.value, observed=male.value + female.value, z_score=None, percent_deviation=(male.value + female.value - opd.value) / opd.value * 100, explanation=f"OPD male plus female disaggregation totals {male.value + female.value:g}, exceeding OPD_TOTAL of {opd.value:g} by {(male.value + female.value - opd.value) / opd.value * 100:.1f}%."))

    # A cluster is a county-level pattern, but each alert remains facility-scoped.
    current_by_county = {}
    for item in submissions:
        late_days = (timezone.localtime(item.submitted_at).date() - item.period.due_date).days
        if late_days > 7:
            current_by_county.setdefault(item.facility.sub_county.county_id, []).append((item, late_days))
    for items in current_by_county.values():
        if len(items) < 2:
            continue
        for item, late_days in items:
            fingerprint = f"{AnomalyAlert.AnomalyType.REPORTING_DELAY_CLUSTER}:{item.facility_id}:{item.period_id}"
            alerts.append(_upsert(fingerprint=fingerprint, submission=item, indicator=None, anomaly_type=AnomalyAlert.AnomalyType.REPORTING_DELAY_CLUSTER, severity=AnomalyAlert.Severity.WARNING, baseline=Decimal("7"), observed=Decimal(str(late_days)), z_score=None, percent_deviation=None, explanation=f"{len(items)} facilities in {item.facility.sub_county.county.name} submitted more than seven days late; this facility was {late_days} days late."))
    return alerts


def scan_all_anomalies():
    return scan_anomalies(facility_queryset=facilities_for_user_queryset())


def facilities_for_user_queryset():
    from facilities.models import Facility
    return Facility.objects.filter(is_active=True)


def transition_anomaly(alert, *, user, status, notes):
    if not notes.strip():
        raise ValueError("Reviewer notes are required for every anomaly decision.")
    alert.status = status
    alert.reviewed_by = user
    alert.reviewer_notes = notes.strip()
    alert.reviewed_at = timezone.now()
    alert.resolved_at = timezone.now() if status == AnomalyAlert.Status.RESOLVED_FALSE_POSITIVE else None
    alert.save(update_fields=["status", "reviewed_by", "reviewer_notes", "reviewed_at", "resolved_at", "updated_at"])
    record_event(user=user, action=f"ANOMALY_{status.upper()}", obj=alert, summary=f"Anomaly {alert.pk} marked {status}.", metadata={"anomaly_type": alert.anomaly_type, "severity": alert.severity, "notes": notes.strip()})
    return alert
