import os

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase


class InitialUserBootstrapTests(TestCase):
    def test_bootstrap_creates_role_users_and_is_idempotent(self):
        old_debug = os.environ.get("DJANGO_DEBUG")
        old_password = os.environ.get("OHDI_BOOTSTRAP_PASSWORD")
        os.environ["DJANGO_DEBUG"] = "True"
        os.environ["OHDI_BOOTSTRAP_PASSWORD"] = "OHDI-Demo-ChangeMe!"
        try:
            call_command("ensure_initial_users")
            call_command("ensure_initial_users")
        finally:
            if old_debug is None:
                os.environ.pop("DJANGO_DEBUG", None)
            else:
                os.environ["DJANGO_DEBUG"] = old_debug
            if old_password is None:
                os.environ.pop("OHDI_BOOTSTRAP_PASSWORD", None)
            else:
                os.environ["OHDI_BOOTSTRAP_PASSWORD"] = old_password

        User = get_user_model()
        self.assertEqual(User.objects.filter(username__in=["ohdi_admin", "county_manager", "subcounty_manager", "facility_officer", "data_analyst"]).count(), 5)
        admin = User.objects.get(username="ohdi_admin")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password("OHDI-Demo-ChangeMe!"))
