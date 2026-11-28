import json
from collections import defaultdict
from decimal import Decimal
from django.db.models import Avg, Count
from django.utils import timezone
from facilities.access import facilities_for_user
from data_management.models import FacilitySubmission, FacilityDataValue


def build_dashboard_context(user):
    facilities = facilities_for_user(user)
    facility_ids = list(facilities.values_list("id", flat=True))
    submissions = FacilitySubmission.objects.filter(facility_id__in=facility_ids).select_related("facility", "period")
    total_facilities = len(facility_ids)
    total_submissions = submissions.count()
    approved = submissions.filter(status=FacilitySubmission.Status.APPROVED).count()
    submitted = submissions.filter(status=FacilitySubmission.Status.SUBMITTED).count()
    average_quality = submissions.exclude(quality_assessment__overall_score__isnull=True).aggregate(avg=Avg("quality_assessment__overall_score"))["avg"]
    # Aggregate OPD totals by month from the most recent 12 reporting periods.
    opd_values = FacilityDataValue.objects.filter(submission__in=submissions, indicator__code="OPD_TOTAL").select_related("submission__period")
    monthly = defaultdict(Decimal)
    for item in opd_values:
        key = f"{item.submission.period.year}-{item.submission.period.month:02d}"
        monthly[key] += item.value
    months = sorted(monthly.keys())[-12:]
    chart_labels = json.dumps(months)
    chart_values = json.dumps([float(monthly[m]) for m in months])
    facility_rows = []
    for facility in facilities.order_by("name")[:12]:
        qs = submissions.filter(facility=facility)
        latest = qs.order_by("-period__year", "-period__month").first()
        score = getattr(getattr(latest, "quality_assessment", None), "overall_score", None) if latest else None
        facility_rows.append({"facility": facility, "submission_count": qs.count(), "latest": latest, "quality": score})
    recent = submissions.order_by("-submitted_at")[:8]
    return {
        "total_facilities": total_facilities,
        "total_submissions": total_submissions,
        "approved_submissions": approved,
        "pending_submissions": submitted,
        "average_quality": round(float(average_quality), 1) if average_quality is not None else None,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "facility_rows": facility_rows,
        "recent_submissions": recent,
        "scope_label": "System-wide" if user.is_superuser or user.role == "SYSTEM_ADMIN" else (user.county.name if user.county_id else (user.sub_county.name if user.sub_county_id else (user.facility.name if user.facility_id else "Assigned scope"))),
    }
