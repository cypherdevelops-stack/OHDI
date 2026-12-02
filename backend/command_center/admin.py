from django.contrib import admin

from .models import HealthAlert, Intervention


@admin.register(HealthAlert)
class HealthAlertAdmin(admin.ModelAdmin):
    list_display = ("title", "severity", "status", "facility", "last_seen")
    list_filter = ("severity", "status", "rule_code")
    search_fields = ("title", "message", "facility__name", "fingerprint")


@admin.register(Intervention)
class InterventionAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "owner", "due_date", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "action", "alert__facility__name")
