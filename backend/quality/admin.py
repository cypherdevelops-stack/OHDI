from django.contrib import admin
from .models import QualityAssessment
@admin.register(QualityAssessment)
class QualityAssessmentAdmin(admin.ModelAdmin):
    list_display = ("submission", "overall_score", "checked_at", "checked_by")
    readonly_fields = ("dimensions", "issues", "checked_at")
