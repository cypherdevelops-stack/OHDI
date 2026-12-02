from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from facilities.access import can_access_facility

from .forms import InterventionForm
from .models import HealthAlert, Intervention
from .services import command_center_summary, generate_operational_alerts, visible_health_alerts


@login_required
def index(request):
    generate_operational_alerts()
    context = command_center_summary(request.user)
    context["recent_alerts"] = context["open_alerts"].order_by("-severity", "-last_seen")[:12]
    context["active_interventions"] = Intervention.objects.filter(alert__in=context["alerts"], status__in=[Intervention.Status.OPEN, Intervention.Status.IN_PROGRESS]).select_related("alert", "owner")[:12]
    return render(request, "command_center/index.html", context)


@login_required
def alert_detail(request, pk):
    alert = get_object_or_404(visible_health_alerts(request.user), pk=pk)
    if request.method == "POST":
        intent = request.POST.get("intent")
        if intent == "acknowledge" and alert.status == HealthAlert.Status.OPEN:
            alert.acknowledge(request.user)
            messages.success(request, "Alert acknowledged and added to the response queue.")
            return redirect("command_center:alert", pk=alert.pk)
        if intent == "resolve" and alert.status != HealthAlert.Status.RESOLVED:
            alert.resolve(request.user, request.POST.get("resolution_notes", ""))
            messages.success(request, "Alert marked as resolved.")
            return redirect("command_center:alert", pk=alert.pk)
        if intent == "create_intervention":
            form = InterventionForm(request.POST)
            if form.is_valid():
                intervention = form.save(commit=False)
                intervention.alert = alert
                intervention.created_by = request.user
                intervention.save()
                messages.success(request, "Intervention added to the response plan.")
                return redirect("command_center:alert", pk=alert.pk)
        else:
            form = InterventionForm()
    else:
        form = InterventionForm()
    return render(request, "command_center/alert_detail.html", {"alert": alert, "form": form, "interventions": alert.interventions.select_related("owner", "created_by")})


@login_required
def intervention_status(request, pk):
    if request.method != "POST":
        return HttpResponseForbidden("POST required")
    intervention = get_object_or_404(Intervention.objects.select_related("alert", "alert__facility"), pk=pk)
    if not can_access_facility(request.user, intervention.alert.facility):
        return HttpResponseForbidden("This intervention is outside your scope.")
    status = request.POST.get("status")
    if status in Intervention.Status.values:
        intervention.mark_status(status)
        messages.success(request, f"Intervention status updated to {intervention.get_status_display()}.")
    return redirect("command_center:alert", pk=intervention.alert_id)
