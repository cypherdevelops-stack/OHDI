from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        SYSTEM_ADMIN = "SYSTEM_ADMIN", "System administrator"
        COUNTY_ADMIN = "COUNTY_ADMIN", "County administrator"
        SUBCOUNTY_ADMIN = "SUBCOUNTY_ADMIN", "Sub-county administrator"
        FACILITY_ADMIN = "FACILITY_ADMIN", "Facility administrator"
        DATA_OFFICER = "DATA_OFFICER", "Health records / data officer"
        DATA_ANALYST = "DATA_ANALYST", "Data analyst"
        READ_ONLY = "READ_ONLY", "Read-only user"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=24, choices=Role.choices, default=Role.READ_ONLY)
    county = models.ForeignKey("facilities.County", null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
    sub_county = models.ForeignKey("facilities.SubCounty", null=True, blank=True, on_delete=models.SET_NULL, related_name="users")
    facility = models.ForeignKey("facilities.Facility", null=True, blank=True, on_delete=models.SET_NULL, related_name="users")

    @property
    def can_submit_data(self):
        return self.is_superuser or self.role in {
            self.Role.SYSTEM_ADMIN, self.Role.COUNTY_ADMIN, self.Role.SUBCOUNTY_ADMIN,
            self.Role.FACILITY_ADMIN, self.Role.DATA_OFFICER,
        }

    def __str__(self):
        return self.get_full_name() or self.username
