from django.conf import settings
from django.db import models
from django.utils import timezone


class HealthAlert(models.Model):
    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RESOLVED = "RESOLVED", "Resolved"

    rule_code = models.CharField(max_length=50)
    fingerprint = models.CharField(max_length=180, unique=True)
    severity = models.CharField(max_length=12, choices=Severity.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    title = models.CharField(max_length=180)
    message = models.TextField()
    facility = models.ForeignKey("facilities.Facility", null=True, blank=True, on_delete=models.PROTECT, related_name="health_alerts")
    county = models.ForeignKey("facilities.County", null=True, blank=True, on_delete=models.PROTECT, related_name="health_alerts")
    sub_county = models.ForeignKey("facilities.SubCounty", null=True, blank=True, on_delete=models.PROTECT, related_name="health_alerts")
    reporting_period = models.ForeignKey("data_management.ReportingPeriod", null=True, blank=True, on_delete=models.PROTECT, related_name="health_alerts")
    detected_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    threshold_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="acknowledged_health_alerts")
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="resolved_health_alerts")
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["status", "-severity", "-last_seen"]
        indexes = [
            models.Index(fields=["status", "severity"]),
            models.Index(fields=["facility", "status"]),
            models.Index(fields=["rule_code", "last_seen"]),
        ]

    def acknowledge(self, user):
        self.status = self.Status.ACKNOWLEDGED
        self.acknowledged_by = user
        self.acknowledged_at = timezone.now()
        self.save(update_fields=["status", "acknowledged_by", "acknowledged_at", "last_seen"])

    def resolve(self, user, notes=""):
        self.status = self.Status.RESOLVED
        self.resolved_by = user
        self.resolved_at = timezone.now()
        self.resolution_notes = notes
        self.save(update_fields=["status", "resolved_by", "resolved_at", "resolution_notes", "last_seen"])

    def __str__(self):
        return f"{self.severity}: {self.title}"


class Intervention(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    alert = models.ForeignKey(HealthAlert, on_delete=models.CASCADE, related_name="interventions")
    title = models.CharField(max_length=180)
    action = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_interventions")
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_interventions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["status", "due_date", "-created_at"]

    def mark_status(self, status):
        self.status = status
        self.completed_at = timezone.now() if status == self.Status.COMPLETED else None
        self.save(update_fields=["status", "completed_at", "updated_at"])

    def __str__(self):
        return self.title
