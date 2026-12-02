from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from data_management.models import FacilityDataValue, FacilitySubmission, Indicator, ReportingPeriod
from facilities.models import County, Facility, SubCounty

from .models import HealthAlert, Intervention
from .services import generate_operational_alerts


User = get_user_model()


@override_settings(STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"}, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class CommandCentreTests(TestCase):
    def setUp(self):
        self.county = County.objects.create(name="Test County", code="TC")
        self.subcounty = SubCounty.objects.create(name="Test Sub-county", code="TC-S1", county=self.county)
        self.facility = Facility.objects.create(name="Test Health Centre", code="TC-F1", sub_county=self.subcounty, level="3")
        self.other_county = County.objects.create(name="Other County", code="OC")
        other_subcounty = SubCounty.objects.create(name="Other Sub-county", code="OC-S1", county=self.other_county)
        self.other_facility = Facility.objects.create(name="Other Facility", code="OC-F1", sub_county=other_subcounty, level="3")
        self.user = User.objects.create_user(username="county-user", email="county@example.com", password="test-pass", role=User.Role.COUNTY_ADMIN, county=self.county)
        self.period, _ = ReportingPeriod.get_or_create_month(2026, 11)
        self.indicators = {}
        specs = [
            ("OPD_TOTAL", "Outpatient visits", True),
            ("OPD_MALE", "Male outpatient visits", True),
            ("OPD_FEMALE", "Female outpatient visits", True),
            ("REFERRALS_OUT", "Referrals out", True),
            ("ESSENTIAL_MEDICINE_STOCKOUT_DAYS", "Stock-out days", False),
        ]
        for code, name, required in specs:
            self.indicators[code] = Indicator.objects.create(code=code, name=name, is_required=required, minimum_value=0, maximum_value=100000)
        self.submission = FacilitySubmission.objects.create(facility=self.facility, period=self.period, submitted_at=timezone.make_aware(datetime(2026, 12, 12)))
        values = {"OPD_TOTAL": 100, "OPD_MALE": 40, "OPD_FEMALE": 60, "REFERRALS_OUT": 4, "ESSENTIAL_MEDICINE_STOCKOUT_DAYS": 10}
        FacilityDataValue.objects.bulk_create([FacilityDataValue(submission=self.submission, indicator=self.indicators[code], value=Decimal(str(value))) for code, value in values.items()])

    def test_rules_create_scoped_stockout_and_late_alerts(self):
        alerts = list(generate_operational_alerts().filter(facility=self.facility))
        self.assertEqual({alert.rule_code for alert in alerts}, {"STOCKOUT", "LATE_REPORT", "REFERRAL_PRESSURE"})
        response = self.client.get(reverse("command_center:index"))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user)
        response = self.client.get(reverse("command_center:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Essential medicine stock-out")

    def test_alert_actions_and_intervention_status_are_persisted(self):
        generate_operational_alerts()
        alert = HealthAlert.objects.get(rule_code="STOCKOUT")
        self.client.force_login(self.user)
        response = self.client.post(reverse("command_center:alert", args=[alert.pk]), {"intent": "acknowledge"})
        self.assertEqual(response.status_code, 302)
        alert.refresh_from_db()
        self.assertEqual(alert.status, HealthAlert.Status.ACKNOWLEDGED)
        response = self.client.post(reverse("command_center:alert", args=[alert.pk]), {"intent": "create_intervention", "title": "Verify stock card", "action": "Create a resupply request", "due_date": "2026-12-20"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Intervention.objects.count(), 1)
        intervention = Intervention.objects.first()
        response = self.client.post(reverse("command_center:intervention-status", args=[intervention.pk]), {"status": Intervention.Status.COMPLETED})
        self.assertEqual(response.status_code, 302)
        intervention.refresh_from_db()
        self.assertEqual(intervention.status, Intervention.Status.COMPLETED)

    def test_user_cannot_open_alert_outside_county_scope(self):
        other_submission = FacilitySubmission.objects.create(facility=self.other_facility, period=self.period)
        FacilityDataValue.objects.create(submission=other_submission, indicator=self.indicators["ESSENTIAL_MEDICINE_STOCKOUT_DAYS"], value=12)
        generate_operational_alerts()
        other_alert = HealthAlert.objects.get(facility=self.other_facility, rule_code="STOCKOUT")
        self.client.force_login(self.user)
        response = self.client.get(reverse("command_center:alert", args=[other_alert.pk]))
        self.assertEqual(response.status_code, 404)
