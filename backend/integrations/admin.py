from django.contrib import admin

from .models import IntegrationEndpoint, IntegrationMapping, IntegrationRun


@admin.register(IntegrationEndpoint)
class IntegrationEndpointAdmin(admin.ModelAdmin):
    list_display = ("name", "system_type", "direction", "is_active", "is_authorized", "authorized_by", "last_sync_at")
    list_filter = ("system_type", "direction", "is_active", "is_authorized")
    search_fields = ("name", "base_url", "standard_version", "owner_name")
    readonly_fields = ("created_by", "authorized_by", "authorized_at", "created_at", "updated_at", "last_sync_at")


@admin.register(IntegrationMapping)
class IntegrationMappingAdmin(admin.ModelAdmin):
    list_display = ("endpoint", "indicator", "external_code", "transform_type", "is_required", "is_active")
    list_filter = ("transform_type", "is_required", "is_active", "endpoint__system_type")
    search_fields = ("endpoint__name", "indicator__code", "external_code", "external_name")


@admin.register(IntegrationRun)
class IntegrationRunAdmin(admin.ModelAdmin):
    list_display = ("endpoint", "run_type", "status", "submission", "records_processed", "records_failed", "started_at")
    list_filter = ("run_type", "status", "endpoint__system_type")
    search_fields = ("endpoint__name", "artifact_name", "error_summary")
    readonly_fields = [field.name for field in IntegrationRun._meta.fields]
