import os

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from audit.services import record_event
from data_management.models import FacilitySubmission

from .adapters import IntegrationAdapterError, export_submission_csv
from .forms import IntegrationEndpointForm, IntegrationMappingForm
from .models import IntegrationEndpoint, IntegrationMapping, IntegrationRun


@staff_member_required
def integration_index(request):
    endpoints = IntegrationEndpoint.objects.prefetch_related("mappings", "runs")
    return render(request, "integrations/index.html", {"endpoints": endpoints})


@staff_member_required
def integration_create(request):
    form = IntegrationEndpointForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        endpoint = form.save(commit=False)
        endpoint.created_by = request.user
        endpoint.is_authorized = False
        endpoint.save()
        messages.success(request, f"Integration endpoint {endpoint.name} created. Authorisation is required before use.")
        return redirect("integrations:detail", pk=endpoint.pk)
    return render(request, "integrations/endpoint_form.html", {"form": form, "heading": "Add integration endpoint", "submit_label": "Save endpoint"})


@staff_member_required
def integration_edit(request, pk):
    endpoint = get_object_or_404(IntegrationEndpoint, pk=pk)
    form = IntegrationEndpointForm(request.POST or None, instance=endpoint)
    if request.method == "POST" and form.is_valid():
        endpoint = form.save()
        messages.success(request, f"Integration endpoint {endpoint.name} updated.")
        return redirect("integrations:detail", pk=endpoint.pk)
    return render(request, "integrations/endpoint_form.html", {"form": form, "heading": f"Edit {endpoint.name}", "submit_label": "Save endpoint", "endpoint": endpoint})


@staff_member_required
def integration_detail(request, pk):
    endpoint = get_object_or_404(IntegrationEndpoint.objects.select_related("authorized_by", "created_by"), pk=pk)
    mappings = endpoint.mappings.select_related("indicator")
    runs = endpoint.runs.select_related("submission", "initiated_by")[:20]
    approved_submissions = FacilitySubmission.objects.filter(status=FacilitySubmission.Status.APPROVED, is_current=True).select_related("facility", "period")[:100]
    return render(request, "integrations/detail.html", {"endpoint": endpoint, "mappings": mappings, "runs": runs, "approved_submissions": approved_submissions})


@staff_member_required
def integration_authorize(request, pk):
    endpoint = get_object_or_404(IntegrationEndpoint, pk=pk)
    if request.method == "POST":
        if endpoint.auth_method != endpoint.AuthMethod.NONE and not endpoint.secret_ref.startswith("secret://") and not os.getenv(endpoint.secret_ref):
            messages.error(request, "The referenced authentication secret is not available in the environment. Endpoint remains unauthorized.")
            return redirect("integrations:detail", pk=pk)
        endpoint.is_authorized = True
        endpoint.authorized_by = request.user
        endpoint.authorized_at = timezone.now()
        endpoint.authorization_notes = request.POST.get("authorization_notes", "").strip()
        endpoint.save(update_fields=["is_authorized", "authorized_by", "authorized_at", "authorization_notes", "updated_at"])
        record_event(user=request.user, action="INTEGRATION_AUTHORIZED", obj=endpoint, summary=f"Authorised integration {endpoint.name}.")
        messages.success(request, f"Integration {endpoint.name} authorised.")
    return redirect("integrations:detail", pk=pk)


@staff_member_required
def integration_deauthorize(request, pk):
    endpoint = get_object_or_404(IntegrationEndpoint, pk=pk)
    if request.method == "POST":
        endpoint.is_authorized = False
        endpoint.save(update_fields=["is_authorized", "updated_at"])
        record_event(user=request.user, action="INTEGRATION_DEAUTHORIZED", obj=endpoint, summary=f"Deauthorised integration {endpoint.name}.")
        messages.success(request, f"Integration {endpoint.name} deauthorised.")
    return redirect("integrations:detail", pk=pk)


@staff_member_required
def mapping_create(request):
    form = IntegrationMappingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        mapping = form.save()
        messages.success(request, f"Mapping {mapping.indicator.code} → {mapping.external_code} saved.")
        return redirect("integrations:detail", pk=mapping.endpoint_id)
    return render(request, "integrations/mapping_form.html", {"form": form, "heading": "Add interoperability mapping", "submit_label": "Save mapping"})


@staff_member_required
def mapping_edit(request, pk):
    mapping = get_object_or_404(IntegrationMapping, pk=pk)
    form = IntegrationMappingForm(request.POST or None, instance=mapping)
    if request.method == "POST" and form.is_valid():
        mapping = form.save()
        messages.success(request, f"Mapping {mapping.indicator.code} → {mapping.external_code} updated.")
        return redirect("integrations:detail", pk=mapping.endpoint_id)
    return render(request, "integrations/mapping_form.html", {"form": form, "heading": "Edit interoperability mapping", "submit_label": "Save mapping", "mapping": mapping})


@staff_member_required
def integration_export(request, endpoint_pk, submission_pk):
    endpoint = get_object_or_404(IntegrationEndpoint, pk=endpoint_pk)
    submission = get_object_or_404(FacilitySubmission.objects.select_related("facility", "period"), pk=submission_pk)
    try:
        content, filename, _run = export_submission_csv(endpoint=endpoint, submission=submission, user=request.user)
    except IntegrationAdapterError as exc:
        messages.error(request, str(exc))
        return redirect("integrations:detail", pk=endpoint.pk)
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
