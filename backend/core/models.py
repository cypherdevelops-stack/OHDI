from django.db import models


class BackupRecord(models.Model):
    class Status(models.TextChoices):
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    filename = models.CharField(max_length=500)
    backend = models.CharField(max_length=40)
    status = models.CharField(max_length=12, choices=Status.choices)
    size_bytes = models.PositiveBigIntegerField(default=0)
    checksum = models.CharField(max_length=128, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.backend} backup {self.created_at:%Y-%m-%d %H:%M}"


class OperationalAlert(models.Model):
    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    component = models.CharField(max_length=80)
    fingerprint = models.CharField(max_length=180)
    severity = models.CharField(max_length=12, choices=Severity.choices)
    message = models.TextField()
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["resolved_at", "-last_seen"]
        constraints = [models.UniqueConstraint(fields=["fingerprint", "resolved_at"], name="unique_alert_fingerprint_state")]

    def __str__(self):
        return f"{self.severity}: {self.component}"
