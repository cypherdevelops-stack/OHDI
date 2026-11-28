from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class OHDIUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("OHDI access", {"fields": ("role", "county", "sub_county", "facility")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("OHDI access", {"fields": ("role", "county", "sub_county", "facility")}),)
    list_display = ("username", "email", "role", "county", "sub_county", "facility", "is_active")
    list_filter = ("role", "is_active", "county")
