from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404, redirect, render

from .catalogue_forms import IndicatorForm, ValidationRuleForm
from .models import Indicator, ValidationRule


@staff_member_required
def catalogue(request):
    query = request.GET.get("q", "").strip()
    indicators = Indicator.objects.prefetch_related("validation_rules")
    if query:
        indicators = indicators.filter(code__icontains=query) | indicators.filter(name__icontains=query)
    return render(request, "catalogue/index.html", {"indicators": indicators, "query": query})


@staff_member_required
def indicator_create(request):
    form = IndicatorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        indicator = form.save()
        messages.success(request, f"Indicator {indicator.code} created.")
        return redirect("catalogue:index")
    return render(request, "catalogue/indicator_form.html", {"form": form, "heading": "Add indicator", "submit_label": "Create indicator"})


@staff_member_required
def indicator_edit(request, pk):
    indicator = get_object_or_404(Indicator, pk=pk)
    form = IndicatorForm(request.POST or None, instance=indicator)
    if request.method == "POST" and form.is_valid():
        indicator = form.save()
        messages.success(request, f"Indicator {indicator.code} updated.")
        return redirect("catalogue:index")
    return render(request, "catalogue/indicator_form.html", {"form": form, "heading": f"Edit {indicator.code}", "submit_label": "Save indicator", "indicator": indicator})


@staff_member_required
def rule_create(request):
    form = ValidationRuleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        rule = form.save()
        messages.success(request, f"Validation rule for {rule.indicator.code} created.")
        return redirect("catalogue:index")
    return render(request, "catalogue/rule_form.html", {"form": form, "heading": "Add validation rule", "submit_label": "Create rule"})


@staff_member_required
def rule_edit(request, pk):
    rule = get_object_or_404(ValidationRule, pk=pk)
    form = ValidationRuleForm(request.POST or None, instance=rule)
    if request.method == "POST" and form.is_valid():
        rule = form.save()
        messages.success(request, f"Validation rule for {rule.indicator.code} updated.")
        return redirect("catalogue:index")
    return render(request, "catalogue/rule_form.html", {"form": form, "heading": f"Edit rule: {rule.name}", "submit_label": "Save rule", "rule": rule})
