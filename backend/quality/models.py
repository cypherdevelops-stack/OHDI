from django.conf import settings
from django.db import models

class QualityAssessment(models.Model):
    submission = models.OneToOneField("data_management.FacilitySubmission", on_delete=models.CASCADE, related_name="quality_assessment")
    overall_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    dimensions = models.JSONField(default=dict)
    issues = models.JSONField(default=list)
    checked_at = models.DateTimeField(auto_now=True)
    checked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    class Meta: ordering = ["-checked_at"]
    def __str__(self): return f"Quality: {self.submission} ({self.overall_score})"


class AnomalyAlert(models.Model):
    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        CRITICAL = "critical", "Critical"

    class AnomalyType(models.TextChoices):
        STATISTICAL_SPIKE = "statistical_spike", "Statistical spike"
        SUDDEN_DROP = "sudden_drop", "Sudden drop"
        CHRONIC_STOCKOUT = "chronic_stockout", "Chronic stock-out"
        REPORTING_DELAY_CLUSTER = "reporting_delay_cluster", "Reporting-delay cluster"
        CROSS_INDICATOR_MISMATCH = "cross_indicator_mismatch", "Cross-indicator mismatch"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED_FALSE_POSITIVE = "resolved_false_positive", "Resolved / false positive"
        ESCALATED = "escalated", "Escalated"

    fingerprint = models.CharField(max_length=220, unique=True)
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="anomaly_alerts")
    reporting_period = models.ForeignKey("data_management.ReportingPeriod", on_delete=models.PROTECT, related_name="anomaly_alerts")
    submission = models.ForeignKey("data_management.FacilitySubmission", on_delete=models.PROTECT, related_name="anomaly_alerts")
    indicator = models.ForeignKey("data_management.Indicator", null=True, blank=True, on_delete=models.PROTECT, related_name="anomaly_alerts")
    severity = models.CharField(max_length=10, choices=Severity.choices)
    anomaly_type = models.CharField(max_length=32, choices=AnomalyType.choices)
    baseline_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    observed_value = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    z_score = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    percent_deviation = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    explanation = models.TextField()
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_anomalies")
    reviewer_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["status", "-severity", "-detected_at"]
        indexes = [
            models.Index(fields=["facility", "reporting_period"]),
            models.Index(fields=["severity", "status"]),
            models.Index(fields=["anomaly_type", "detected_at"]),
        ]

    def __str__(self):
        return f"{self.get_severity_display()}: {self.get_anomaly_type_display()} at {self.facility.code}"
