from django.contrib import admin

from .models import BackupRecord, OperationalAlert


@admin.register(BackupRecord)
class BackupRecordAdmin(admin.ModelAdmin):
    list_display = ("created_at", "backend", "status", "size_bytes", "checksum")
    list_filter = ("backend", "status")
    search_fields = ("filename", "checksum", "error_message")
    readonly_fields = [field.name for field in BackupRecord._meta.fields]


@admin.register(OperationalAlert)
class OperationalAlertAdmin(admin.ModelAdmin):
    list_display = ("component", "severity", "message", "last_seen", "resolved_at")
    list_filter = ("component", "severity", "resolved_at")
    search_fields = ("component", "fingerprint", "message")
    readonly_fields = ("first_seen", "last_seen")
