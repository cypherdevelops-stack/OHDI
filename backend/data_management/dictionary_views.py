from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from audit.services import record_event

from .dictionary_forms import DataDictionaryForm
from .models import DataDictionaryEntry, Indicator


@staff_member_required
def dictionary_index(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    entries = DataDictionaryEntry.objects.select_related("indicator", "approved_by", "created_by")
    if query:
        entries = entries.filter(indicator__code__icontains=query) | entries.filter(indicator__name__icontains=query) | entries.filter(official_name__icontains=query)
    if status in dict(DataDictionaryEntry.Status.choices):
        entries = entries.filter(status=status)
    return render(request, "dictionary/index.html", {
        "entries": entries,
        "query": query,
        "status_filter": status,
        "status_choices": DataDictionaryEntry.Status.choices,
    })


@staff_member_required
def dictionary_create(request):
    form = DataDictionaryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        entry = form.save(commit=False)
        entry.version = DataDictionaryEntry.objects.filter(indicator=entry.indicator).count() + 1
        entry.status = DataDictionaryEntry.Status.DRAFT
        entry.is_current = False
        entry.created_by = request.user
        entry.save()
        messages.success(request, f"Draft definition v{entry.version} created for {entry.indicator.code}.")
        return redirect("dictionary:detail", pk=entry.pk)
    return render(request, "dictionary/form.html", {"form": form, "heading": "Create data dictionary definition", "submit_label": "Save draft"})


@staff_member_required
def dictionary_edit(request, pk):
    entry = get_object_or_404(DataDictionaryEntry, pk=pk)
    if entry.status != DataDictionaryEntry.Status.DRAFT:
        messages.info(request, "Published definitions are immutable. Create a new version to propose changes.")
        return redirect("dictionary:detail", pk=entry.pk)
    form = DataDictionaryForm(request.POST or None, instance=entry)
    if request.method == "POST" and form.is_valid():
        entry = form.save()
        messages.success(request, f"Draft definition v{entry.version} updated.")
        return redirect("dictionary:detail", pk=entry.pk)
    return render(request, "dictionary/form.html", {"form": form, "heading": f"Edit {entry.indicator.code} definition v{entry.version}", "submit_label": "Save draft", "entry": entry})


@staff_member_required
def dictionary_new_version(request, pk):
    source = get_object_or_404(DataDictionaryEntry, pk=pk)
    if source.status == DataDictionaryEntry.Status.DRAFT:
        messages.info(request, "This definition is already a draft. Edit it before publishing.")
        return redirect("dictionary:edit", pk=source.pk)
    entry = DataDictionaryEntry.objects.create(
        indicator=source.indicator,
        version=DataDictionaryEntry.objects.filter(indicator=source.indicator).count() + 1,
        status=DataDictionaryEntry.Status.DRAFT,
        official_name=source.official_name,
        definition=source.definition,
        purpose=source.purpose,
        measure_type=source.measure_type,
        numerator=source.numerator,
        denominator=source.denominator,
        calculation_method=source.calculation_method,
        inclusion_criteria=source.inclusion_criteria,
        exclusion_criteria=source.exclusion_criteria,
        disaggregations=source.disaggregations,
        data_source=source.data_source,
        reporting_frequency=source.reporting_frequency,
        reporting_unit=source.reporting_unit,
        standard_reference=source.standard_reference,
        source_document_url=source.source_document_url,
        effective_from=source.effective_from,
        effective_to=None,
        notes=source.notes,
        created_by=request.user,
    )
    messages.success(request, f"Draft definition v{entry.version} created from v{source.version}.")
    return redirect("dictionary:edit", pk=entry.pk)


def _publish_errors(entry):
    required = {
        "official_name": "official name",
        "definition": "definition",
        "inclusion_criteria": "inclusion criteria",
        "exclusion_criteria": "exclusion criteria",
        "disaggregations": "approved disaggregations",
        "data_source": "data source",
        "reporting_frequency": "reporting frequency",
        "reporting_unit": "reporting unit",
        "standard_reference": "approved standard reference",
        "effective_from": "effective-from date",
    }
    return [f"{label.title()} is required before publishing." for field, label in required.items() if not getattr(entry, field)]


@staff_member_required
@transaction.atomic
def dictionary_publish(request, pk):
    entry = get_object_or_404(DataDictionaryEntry.objects.select_for_update().select_related("indicator"), pk=pk)
    if request.method != "POST" or entry.status != DataDictionaryEntry.Status.DRAFT:
        return redirect("dictionary:detail", pk=pk)
    errors = _publish_errors(entry)
    if errors:
        for error in errors:
            messages.error(request, error)
        return redirect("dictionary:detail", pk=pk)
    today = timezone.localdate()
    DataDictionaryEntry.objects.filter(indicator=entry.indicator, status=DataDictionaryEntry.Status.ACTIVE, is_current=True).exclude(pk=entry.pk).update(
        status=DataDictionaryEntry.Status.RETIRED,
        is_current=False,
        effective_to=today,
        updated_at=timezone.now(),
    )
    entry.status = DataDictionaryEntry.Status.ACTIVE
    entry.is_current = True
    entry.approved_by = request.user
    entry.approved_at = timezone.now()
    entry.save(update_fields=["status", "is_current", "approved_by", "approved_at", "updated_at"])
    record_event(user=request.user, action="DICTIONARY_PUBLISHED", obj=entry, summary=f"Published {entry.indicator.code} definition v{entry.version}.", metadata={"indicator": entry.indicator.code, "version": entry.version, "standard_reference": entry.standard_reference})
    messages.success(request, f"Definition v{entry.version} for {entry.indicator.code} is now active.")
    return redirect("dictionary:detail", pk=pk)


@staff_member_required
@transaction.atomic
def dictionary_retire(request, pk):
    entry = get_object_or_404(DataDictionaryEntry.objects.select_for_update(), pk=pk)
    if request.method == "POST" and entry.status == DataDictionaryEntry.Status.ACTIVE:
        entry.status = DataDictionaryEntry.Status.RETIRED
        entry.is_current = False
        entry.effective_to = entry.effective_to or timezone.localdate()
        entry.save(update_fields=["status", "is_current", "effective_to", "updated_at"])
        record_event(user=request.user, action="DICTIONARY_RETIRED", obj=entry, summary=f"Retired {entry.indicator.code} definition v{entry.version}.")
        messages.success(request, f"Definition v{entry.version} retired.")
    return redirect("dictionary:detail", pk=pk)


@staff_member_required
def dictionary_detail(request, pk):
    entry = get_object_or_404(DataDictionaryEntry.objects.select_related("indicator", "created_by", "approved_by"), pk=pk)
    versions = DataDictionaryEntry.objects.filter(indicator=entry.indicator).select_related("approved_by").order_by("-version")
    return render(request, "dictionary/detail.html", {"entry": entry, "versions": versions})
