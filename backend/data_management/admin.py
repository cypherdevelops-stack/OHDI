from django.contrib import admin
from .models import ReportingPeriod, Indicator, ValidationRule, FacilitySubmission, FacilityDataValue

@admin.register(ReportingPeriod)
class ReportingPeriodAdmin(admin.ModelAdmin):
    list_display = ("year", "month", "start_date", "end_date", "due_date", "is_open")
    list_filter = ("year", "is_open")

@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "category", "unit", "is_required", "is_active")
    list_filter = ("category", "is_required", "is_active")
    search_fields = ("code", "name")

@admin.register(ValidationRule)
class ValidationRuleAdmin(admin.ModelAdmin):
    list_display = ("indicator", "name", "rule_type", "severity", "is_active", "display_order")
    list_filter = ("rule_type", "severity", "is_active")
    search_fields = ("indicator__code", "indicator__name", "name")

class DataValueInline(admin.TabularInline):
    model = FacilityDataValue
    extra = 0

@admin.register(FacilitySubmission)
class FacilitySubmissionAdmin(admin.ModelAdmin):
    list_display = ("facility", "period", "version", "is_current", "status", "created_by", "reviewed_by", "submitted_at")
    list_filter = ("status", "is_current", "period__year", "facility__sub_county__county")
    search_fields = ("facility__name", "facility__code", "review_notes")
    inlines = [DataValueInline]
