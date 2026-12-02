import json
from statistics import mean, pstdev

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from data_management.models import FacilityDataValue, FacilitySubmission
from facilities.access import facilities_for_user

from .anomaly_detector import scan_anomalies, transition_anomaly
from .models import AnomalyAlert


def _scoped_alerts(user):
    return AnomalyAlert.objects.filter(facility__in=facilities_for_user(user)).select_related("facility", "reporting_period", "submission", "indicator", "reviewed_by")


@login_required
def anomaly_list(request):
    scan_anomalies(facility_queryset=facilities_for_user(request.user))
    alerts = _scoped_alerts(request.user)
    if request.GET.get("severity"):
        alerts = alerts.filter(severity=request.GET["severity"])
    if request.GET.get("status"):
        alerts = alerts.filter(status=request.GET["status"])
    return render(request, "anomalies/index.html", {"alerts": alerts[:100], "active_count": alerts.exclude(status=AnomalyAlert.Status.RESOLVED_FALSE_POSITIVE).count(), "critical_count": alerts.filter(severity=AnomalyAlert.Severity.CRITICAL).exclude(status=AnomalyAlert.Status.RESOLVED_FALSE_POSITIVE).count()})


@login_required
def anomaly_detail(request, pk):
    alert = get_object_or_404(_scoped_alerts(request.user), pk=pk)
    if request.method == "POST":
        status = request.POST.get("status")
        notes = request.POST.get("reviewer_notes", "")
        if status not in {value for value, _ in AnomalyAlert.Status.choices} or not notes.strip():
            messages.error(request, "Choose a valid decision and provide mandatory reviewer notes.")
        else:
            transition_anomaly(alert, user=request.user, status=status, notes=notes)
            messages.success(request, "Anomaly decision recorded and added to the audit trail.")
            return redirect("anomalies:detail", pk=alert.pk)

    chart = {"labels": [], "observed": [], "lower": [], "upper": [], "anomaly": []}
    if alert.indicator_id:
        reports = list(FacilitySubmission.objects.filter(facility=alert.facility, is_current=True).select_related("period").order_by("-period__year", "-period__month")[:12])[::-1]
        observations = []
        for report in reports:
            value = FacilityDataValue.objects.filter(submission=report, indicator=alert.indicator).first()
            observations.append((report, float(value.value) if value else None))
        for index, (report, observed) in enumerate(observations):
            prior = [value for _, value in observations[max(0, index - 6):index] if value is not None]
            baseline = mean(prior) if prior else observed
            deviation = pstdev(prior) if len(prior) > 1 else 0
            chart["labels"].append(str(report.period))
            chart["observed"].append(observed)
            chart["lower"].append(round(baseline - (2 * deviation), 2) if baseline is not None else None)
            chart["upper"].append(round(baseline + (2 * deviation), 2) if baseline is not None else None)
            chart["anomaly"].append(observed if report.pk == alert.submission_id else None)
    return render(request, "anomalies/detail.html", {"alert": alert, "chart_json": json.dumps(chart)})
