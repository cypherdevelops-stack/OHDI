import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


User = get_user_model()


USER_SPECS = (
    ("OHDI_ADMIN_USERNAME", "OHDI_ADMIN_EMAIL", "OHDI_ADMIN_PASSWORD", "ohdi_admin", "ohdi_admin@ohdi.local", User.Role.SYSTEM_ADMIN),
    ("OHDI_COUNTY_MANAGER_USERNAME", "OHDI_COUNTY_MANAGER_EMAIL", "OHDI_COUNTY_MANAGER_PASSWORD", "county_manager", "county_manager@ohdi.local", User.Role.COUNTY_ADMIN),
    ("OHDI_SUBCOUNTY_MANAGER_USERNAME", "OHDI_SUBCOUNTY_MANAGER_EMAIL", "OHDI_SUBCOUNTY_MANAGER_PASSWORD", "subcounty_manager", "subcounty_manager@ohdi.local", User.Role.SUBCOUNTY_ADMIN),
    ("OHDI_FACILITY_OFFICER_USERNAME", "OHDI_FACILITY_OFFICER_EMAIL", "OHDI_FACILITY_OFFICER_PASSWORD", "facility_officer", "facility_officer@ohdi.local", User.Role.DATA_OFFICER),
    ("OHDI_DATA_ANALYST_USERNAME", "OHDI_DATA_ANALYST_EMAIL", "OHDI_DATA_ANALYST_PASSWORD", "data_analyst", "data_analyst@ohdi.local", User.Role.DATA_ANALYST),
)


class Command(BaseCommand):
    help = "Create the configured role-level users when they do not already exist."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report what would be created without changing the database.")

    def handle(self, *args, **options):
        enabled = os.getenv("OHDI_BOOTSTRAP_USERS", "True").lower() in {"1", "true", "yes", "on"}
        if not enabled:
            self.stdout.write("Initial-user bootstrap is disabled by OHDI_BOOTSTRAP_USERS.")
            return

        created = 0
        existing = 0
        for username_key, email_key, password_key, default_username, default_email, role in USER_SPECS:
            username = os.getenv(username_key, default_username).strip()
            email = os.getenv(email_key, default_email).strip().lower()
            password = os.getenv(password_key, os.getenv("OHDI_BOOTSTRAP_PASSWORD", "")).strip()
            user = User.objects.filter(username=username).first()
            if user:
                existing += 1
                self.stdout.write(f"Existing user preserved: {username} ({user.role})")
                continue

            if not password:
                if settings.DEBUG:
                    password = "OHDI-Demo-ChangeMe!"
                else:
                    raise CommandError(f"{password_key} must be set before creating {username} in a non-debug environment.")
            if User.objects.filter(email__iexact=email).exists():
                raise CommandError(f"{email_key} is already used by another account: {email}")
            if options["dry_run"]:
                self.stdout.write(f"Would create: {username} ({role})")
                continue

            user = User(username=username, email=email, role=role, is_active=True)
            if role == User.Role.SYSTEM_ADMIN:
                user.is_staff = True
                user.is_superuser = True
            user.set_password(password)
            user.save()
            created += 1
            self.stdout.write(self.style.SUCCESS(f"Created initial user: {username} ({role})"))

        self.stdout.write(self.style.SUCCESS(f"Initial-user bootstrap complete: {created} created, {existing} existing and preserved."))
