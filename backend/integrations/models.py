from django.conf import settings
from django.db import models
from django.utils import timezone


class IntegrationEndpoint(models.Model):
    class SystemType(models.TextChoices):
        CSV = "CSV", "CSV exchange"
        DHIS2 = "DHIS2", "DHIS2"
        FHIR = "FHIR", "FHIR"
        REST = "REST", "Generic REST API"
        SFTP = "SFTP", "SFTP"

    class Direction(models.TextChoices):
        INBOUND = "INBOUND", "Inbound"
        OUTBOUND = "OUTBOUND", "Outbound"
        BIDIRECTIONAL = "BIDIRECTIONAL", "Bidirectional"

    class AuthMethod(models.TextChoices):
        NONE = "NONE", "No authentication"
        API_KEY = "API_KEY", "API key"
        OAUTH2 = "OAUTH2", "OAuth 2.0"
        BASIC = "BASIC", "Basic authentication"
        SSH_KEY = "SSH_KEY", "SSH key"

    name = models.CharField(max_length=180, unique=True)
    system_type = models.CharField(max_length=12, choices=SystemType.choices)
    direction = models.CharField(max_length=16, choices=Direction.choices)
    base_url = models.URLField(blank=True)
    auth_method = models.CharField(max_length=12, choices=AuthMethod.choices, default=AuthMethod.NONE)
    secret_ref = models.CharField(max_length=180, blank=True, help_text="Environment variable or secret-manager reference; never store the secret itself.")
    standard_version = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    is_authorized = models.BooleanField(default=False)
    authorization_notes = models.TextField(blank=True)
    authorized_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="authorized_integrations")
    authorized_at = models.DateTimeField(null=True, blank=True)
    owner_name = models.CharField(max_length=180, blank=True)
    contact_email = models.EmailField(blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_integrations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class IntegrationMapping(models.Model):
    class TransformType(models.TextChoices):
        IDENTITY = "IDENTITY", "Pass through"
        SCALE = "SCALE", "Multiply by scale"
        OFFSET = "OFFSET", "Add offset"
        SCALE_OFFSET = "SCALE_OFFSET", "Scale then add offset"

    endpoint = models.ForeignKey(IntegrationEndpoint, on_delete=models.CASCADE, related_name="mappings")
    indicator = models.ForeignKey("data_management.Indicator", on_delete=models.PROTECT, related_name="integration_mappings")
    external_code = models.CharField(max_length=120)
    external_name = models.CharField(max_length=255, blank=True)
    external_unit = models.CharField(max_length=80, blank=True)
    transform_type = models.CharField(max_length=16, choices=TransformType.choices, default=TransformType.IDENTITY)
    scale = models.DecimalField(max_digits=14, decimal_places=6, default=1)
    offset = models.DecimalField(max_digits=14, decimal_places=6, default=0)
    is_required = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["endpoint__name", "external_code"]
        constraints = [
            models.UniqueConstraint(fields=["endpoint", "external_code"], name="unique_external_code_per_endpoint"),
            models.UniqueConstraint(fields=["endpoint", "indicator"], name="unique_indicator_mapping_per_endpoint"),
        ]

    def __str__(self):
        return f"{self.endpoint.name}: {self.indicator.code} → {self.external_code}"


class IntegrationRun(models.Model):
    class RunType(models.TextChoices):
        EXPORT = "EXPORT", "Export"
        IMPORT = "IMPORT", "Import"
        VALIDATION = "VALIDATION", "Mapping validation"

    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    endpoint = models.ForeignKey(IntegrationEndpoint, on_delete=models.PROTECT, related_name="runs")
    submission = models.ForeignKey("data_management.FacilitySubmission", null=True, blank=True, on_delete=models.SET_NULL, related_name="integration_runs")
    run_type = models.CharField(max_length=12, choices=RunType.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.RUNNING)
    initiated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="integration_runs")
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    records_processed = models.PositiveIntegerField(default=0)
    records_failed = models.PositiveIntegerField(default=0)
    error_summary = models.TextField(blank=True)
    artifact_name = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.endpoint.name} {self.run_type} {self.started_at:%Y-%m-%d %H:%M}"
