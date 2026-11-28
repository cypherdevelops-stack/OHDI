from django.contrib import admin
from .models import AuditEvent
@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "object_type", "object_id")
    list_filter = ("action", "created_at")
    search_fields = ("summary", "object_id", "user__username")
    readonly_fields = ("user", "action", "object_type", "object_id", "summary", "metadata", "created_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
