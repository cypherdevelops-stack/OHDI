from django import forms

from .models import Indicator, ValidationRule


class IndicatorForm(forms.ModelForm):
    class Meta:
        model = Indicator
        fields = ("code", "name", "category", "unit", "description", "is_required", "is_active", "minimum_value", "maximum_value", "display_order")
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()

    def clean(self):
        cleaned = super().clean()
        minimum = cleaned.get("minimum_value")
        maximum = cleaned.get("maximum_value")
        if minimum is not None and maximum is not None and minimum > maximum:
            self.add_error("maximum_value", "Maximum value must be greater than or equal to minimum value.")
        return cleaned


class ValidationRuleForm(forms.ModelForm):
    class Meta:
        model = ValidationRule
        fields = (
            "indicator", "name", "rule_type", "severity", "minimum_value", "maximum_value",
            "allowed_values", "comparison_indicator", "comparison_operator", "message", "is_active", "display_order",
        )
        widgets = {"message": forms.TextInput(attrs={"placeholder": "Optional user-facing validation message"})}

    def clean(self):
        cleaned = super().clean()
        rule_type = cleaned.get("rule_type")
        if rule_type == ValidationRule.RuleType.RANGE:
            minimum = cleaned.get("minimum_value")
            maximum = cleaned.get("maximum_value")
            if minimum is None and maximum is None:
                raise forms.ValidationError("A range rule needs a minimum or maximum value.")
            if minimum is not None and maximum is not None and minimum > maximum:
                self.add_error("maximum_value", "Maximum value must be greater than or equal to minimum value.")
        elif rule_type == ValidationRule.RuleType.ALLOWED_VALUES and not cleaned.get("allowed_values", "").strip():
            self.add_error("allowed_values", "Enter at least one allowed value.")
        elif rule_type == ValidationRule.RuleType.COMPARE:
            if not cleaned.get("comparison_indicator"):
                self.add_error("comparison_indicator", "Choose the indicator to compare against.")
            if not cleaned.get("comparison_operator"):
                self.add_error("comparison_operator", "Choose a comparison operator.")
            elif cleaned.get("indicator") == cleaned.get("comparison_indicator"):
                self.add_error("comparison_indicator", "An indicator cannot be compared with itself.")
        indicator = cleaned.get("indicator")
        name = cleaned.get("name")
        if indicator and name:
            duplicate = ValidationRule.objects.filter(indicator=indicator, name__iexact=name)
            if self.instance.pk:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                self.add_error("name", "This indicator already has a rule with that name.")
        return cleaned
