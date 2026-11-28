from django.contrib import admin
from .models import County, SubCounty, Facility

@admin.register(County)
class CountyAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active")
    search_fields = ("name", "code")

@admin.register(SubCounty)
class SubCountyAdmin(admin.ModelAdmin):
    list_display = ("name", "county", "code", "is_active")
    list_filter = ("county", "is_active")
    search_fields = ("name", "code")

@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "sub_county", "level", "ownership", "is_active")
    list_filter = ("level", "ownership", "is_active", "sub_county__county")
    search_fields = ("name", "code", "sub_county__name")
