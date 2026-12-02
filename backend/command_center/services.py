from collections import defaultdict
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from data_management.models import FacilityDataValue, FacilitySubmission, Indicator
from facilities.access import facilities_for_user

from .models import HealthAlert


def _upsert_alert(*, rule_code, fingerprint, severity, title, message, facility, period, detected=None, threshold=None):
    alert, created = HealthAlert.objects.get_or_create(
        fingerprint=fingerprint,
        defaults={
            "rule_code": rule_code,
            "severity": severity,
            "title": title,
            "message": message,
            "facility": facility,
            "county": facility.sub_county.county,
            "sub_county": facility.sub_county,
            "reporting_period": period,
            "detected_value": detected,
            "threshold_value": threshold,
        },
    )
    if not created:
        alert.rule_code = rule_code
        alert.severity = severity
        alert.title = title
        alert.message = message
        alert.detected_value = detected
        alert.threshold_value = threshold
        alert.reporting_period = period
        alert.last_seen = timezone.now()
        if alert.status == HealthAlert.Status.RESOLVED:
            alert.status = HealthAlert.Status.OPEN
            alert.resolved_at = None
            alert.resolved_by = None
            alert.resolution_notes = ""
        alert.save(update_fields=["rule_code", "severity", "title", "message", "detected_value", "threshold_value", "reporting_period", "last_seen", "status", "resolved_at", "resolved_by", "resolution_notes"])
    return alert


def _values(submission):
    return {
        item.indicator.code: item.value
        for item in FacilityDataValue.objects.filter(submission=submission).select_related("indicator")
    }


def generate_operational_alerts(facility_queryset=None):
    """Evaluate deterministic service-delivery rules against current reports."""
    facilities = facility_queryset if facility_queryset is not None else facilities_for_user_queryset()
    required_codes = set(Indicator.objects.filter(is_active=True, is_required=True).values_list("code", flat=True))
    seen = set()
    for facility in facilities.select_related("sub_county", "sub_county__county"):
        reports = list(
            FacilitySubmission.objects.filter(facility=facility, is_current=True)
            .select_related("period")
            .order_by("-period__year", "-period__month")[:2]
        )
        if not reports:
            fingerprint = f"NO_REPORT:{facility.pk}"
            seen.add(fingerprint)
            _upsert_alert(rule_code="NO_REPORT", fingerprint=fingerprint, severity=HealthAlert.Severity.WARNING, title="No current facility return", message=f"{facility.name} has no current monthly submission available for county review.", facility=facility, period=None, threshold=1)
            continue
        latest = reports[0]
        values = _values(latest)
        period_key = latest.period_id

        stockout = values.get("ESSENTIAL_MEDICINE_STOCKOUT_DAYS")
        if stockout is not None and stockout >= 7:
            fingerprint = f"STOCKOUT:{facility.pk}:{period_key}"
            seen.add(fingerprint)
            severity = HealthAlert.Severity.CRITICAL if stockout >= 10 else HealthAlert.Severity.WARNING
            _upsert_alert(rule_code="STOCKOUT", fingerprint=fingerprint, severity=severity, title="Essential medicine stock-out", message=f"{facility.name} reported {stockout:g} stock-out days in {latest.period}; check resupply, redistribution and ordering constraints.", facility=facility, period=latest.period, detected=stockout, threshold=7)

        late_days = max(0, (latest.submitted_at.date() - latest.period.due_date).days)
        if late_days > 3:
            fingerprint = f"LATE_REPORT:{facility.pk}:{period_key}"
            seen.add(fingerprint)
            severity = HealthAlert.Severity.CRITICAL if late_days > 7 else HealthAlert.Severity.WARNING
            _upsert_alert(rule_code="LATE_REPORT", fingerprint=fingerprint, severity=severity, title="Late monthly report", message=f"{facility.name} submitted its {latest.period} return {late_days} days after the reporting deadline; follow up on connectivity, staffing or register completion.", facility=facility, period=latest.period, detected=late_days, threshold=3)

        missing = required_codes - set(values)
        if len(missing) >= 2:
            fingerprint = f"INCOMPLETE:{facility.pk}:{period_key}"
            seen.add(fingerprint)
            _upsert_alert(rule_code="INCOMPLETE", fingerprint=fingerprint, severity=HealthAlert.Severity.WARNING, title="Incomplete facility return", message=f"{facility.name} is missing {len(missing)} required indicators for {latest.period}: {', '.join(sorted(missing))}.", facility=facility, period=latest.period, detected=len(missing), threshold=2)

        opd = values.get("OPD_TOTAL") or Decimal("0")
        referrals = values.get("REFERRALS_OUT") or Decimal("0")
        referral_rate = referrals / opd if opd else Decimal("0")
        if referral_rate >= Decimal("0.015"):
            fingerprint = f"REFERRAL_PRESSURE:{facility.pk}:{period_key}"
            seen.add(fingerprint)
            _upsert_alert(rule_code="REFERRAL_PRESSURE", fingerprint=fingerprint, severity=HealthAlert.Severity.WARNING, title="High outbound referral pressure", message=f"{facility.name} referred {referrals:g} cases from {opd:g} OPD visits ({referral_rate * 100:.1f}%). Review capacity, diagnostics and transport barriers.", facility=facility, period=latest.period, detected=referral_rate * 100, threshold=Decimal("1.5"))

        if len(reports) == 2:
            previous_values = _values(reports[1])
            previous_opd = previous_values.get("OPD_TOTAL") or Decimal("0")
            if previous_opd and opd <= previous_opd * Decimal("0.8"):
                drop = (Decimal("1") - (opd / previous_opd)) * 100
                fingerprint = f"SERVICE_DROP:{facility.pk}:{period_key}"
                seen.add(fingerprint)
                _upsert_alert(rule_code="SERVICE_DROP", fingerprint=fingerprint, severity=HealthAlert.Severity.WARNING, title="Sharp OPD service drop", message=f"{facility.name} reported a {drop:.1f}% fall in OPD visits from {previous_opd:g} to {opd:g}; validate the register and investigate access or staffing disruption.", facility=facility, period=latest.period, detected=drop, threshold=20)

    facility_ids = facilities.values_list("id", flat=True)
    stale = HealthAlert.objects.filter(facility_id__in=facility_ids, status__in=[HealthAlert.Status.OPEN, HealthAlert.Status.ACKNOWLEDGED])
    for alert in stale.exclude(fingerprint__in=seen):
        alert.resolve(None, "Condition no longer detected by the latest rule evaluation.")
    return HealthAlert.objects.filter(fingerprint__in=seen).order_by("status", "-severity", "-last_seen")


def facilities_for_user_queryset():
    from facilities.models import Facility

    return Facility.objects.filter(is_active=True)


def visible_health_alerts(user):
    facilities = facilities_for_user(user)
    return HealthAlert.objects.filter(facility__in=facilities).select_related("facility", "county", "sub_county", "reporting_period")


def command_center_summary(user):
    facilities = facilities_for_user(user)
    alerts = visible_health_alerts(user)
    open_alerts = alerts.filter(status__in=[HealthAlert.Status.OPEN, HealthAlert.Status.ACKNOWLEDGED])
    latest_reports = FacilitySubmission.objects.filter(facility__in=facilities, is_current=True).select_related("facility", "period")
    latest_by_facility = {}
    for report in latest_reports.order_by("-period__year", "-period__month"):
        latest_by_facility.setdefault(report.facility_id, report)
    county_rows = []
    counties = facilities.values("sub_county__county_id", "sub_county__county__name").distinct().order_by("sub_county__county__name")
    for row in counties:
        county_id = row["sub_county__county_id"]
        county_facilities = [f for f in facilities if f.sub_county.county_id == county_id]
        county_alerts = open_alerts.filter(county_id=county_id)
        report_count = sum(1 for f in county_facilities if f.pk in latest_by_facility)
        county_rows.append({"name": row["sub_county__county__name"], "facility_count": len(county_facilities), "report_count": report_count, "readiness_pct": round(report_count / len(county_facilities) * 100) if county_facilities else 0, "alert_count": county_alerts.count(), "critical_count": county_alerts.filter(severity=HealthAlert.Severity.CRITICAL).count()})
    return {
        "facilities": facilities,
        "alerts": alerts,
        "open_alerts": open_alerts,
        "critical_alerts": open_alerts.filter(severity=HealthAlert.Severity.CRITICAL),
        "warning_alerts": open_alerts.filter(severity=HealthAlert.Severity.WARNING),
        "latest_report_count": len(latest_by_facility),
        "county_rows": county_rows,
    }
