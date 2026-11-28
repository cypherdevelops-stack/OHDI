from django import forms

from .models import IntegrationEndpoint, IntegrationMapping


class IntegrationEndpointForm(forms.ModelForm):
    class Meta:
        model = IntegrationEndpoint
        fields = ("name", "system_type", "direction", "base_url", "auth_method", "secret_ref", "standard_version", "is_active", "owner_name", "contact_email", "notes")
        widgets = {"notes": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("auth_method") != IntegrationEndpoint.AuthMethod.NONE and not cleaned.get("secret_ref"):
            self.add_error("secret_ref", "Use an environment-variable or secret-manager reference for authenticated endpoints.")
        if cleaned.get("system_type") != IntegrationEndpoint.SystemType.CSV and not cleaned.get("base_url"):
            self.add_error("base_url", "A base URL is required for network integrations.")
        return cleaned


class IntegrationMappingForm(forms.ModelForm):
    class Meta:
        model = IntegrationMapping
        fields = ("endpoint", "indicator", "external_code", "external_name", "external_unit", "transform_type", "scale", "offset", "is_required", "is_active", "notes")
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        cleaned = super().clean()
        transform = cleaned.get("transform_type")
        if transform in {IntegrationMapping.TransformType.SCALE, IntegrationMapping.TransformType.SCALE_OFFSET} and not cleaned.get("scale"):
            self.add_error("scale", "Provide a scale value for this transformation.")
        return cleaned
