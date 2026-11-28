from django import forms

from .models import DataDictionaryEntry


class DataDictionaryForm(forms.ModelForm):
    class Meta:
        model = DataDictionaryEntry
        fields = (
            "indicator", "official_name", "definition", "purpose", "measure_type", "numerator", "denominator",
            "calculation_method", "inclusion_criteria", "exclusion_criteria", "disaggregations", "data_source",
            "reporting_frequency", "reporting_unit", "standard_reference", "source_document_url", "effective_from",
            "effective_to", "notes",
        )
        widgets = {
            "definition": forms.Textarea(attrs={"rows": 4}),
            "purpose": forms.Textarea(attrs={"rows": 3}),
            "numerator": forms.Textarea(attrs={"rows": 3}),
            "denominator": forms.Textarea(attrs={"rows": 3}),
            "calculation_method": forms.Textarea(attrs={"rows": 3}),
            "inclusion_criteria": forms.Textarea(attrs={"rows": 4}),
            "exclusion_criteria": forms.Textarea(attrs={"rows": 4}),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "effective_from": forms.DateInput(attrs={"type": "date"}),
            "effective_to": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("effective_from")
        end = cleaned.get("effective_to")
        if start and end and end < start:
            self.add_error("effective_to", "The effective-to date cannot be earlier than the effective-from date.")
        return cleaned

    def validate_for_publish(self):
        required_fields = {
            "official_name": "The official name is required before publishing.",
            "definition": "The approved reporting definition is required before publishing.",
            "inclusion_criteria": "Inclusion criteria are required before publishing.",
            "exclusion_criteria": "Exclusion criteria are required before publishing.",
            "disaggregations": "Approved disaggregations are required before publishing.",
            "data_source": "The data source is required before publishing.",
            "reporting_frequency": "The reporting frequency is required before publishing.",
            "reporting_unit": "The reporting unit is required before publishing.",
            "standard_reference": "The approved standard reference is required before publishing.",
            "effective_from": "The effective-from date is required before publishing.",
        }
        for field_name, message in required_fields.items():
            if not self.cleaned_data.get(field_name):
                self.add_error(field_name, message)
        if self.errors:
            raise forms.ValidationError("Complete all governance fields before publishing this definition.")
