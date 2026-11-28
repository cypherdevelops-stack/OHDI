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
