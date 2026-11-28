from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from data_management.models import FacilityDataValue, FacilitySubmission, Indicator, ReportingPeriod
from facilities.models import County, Facility, SubCounty

from .adapters import IntegrationAdapterError, export_submission_csv
from .models import IntegrationEndpoint, IntegrationMapping, IntegrationRun


class IntegrationAdapterTests(TestCase):
    def setUp(self):
        county = County.objects.create(name="Integration County", code="IC")
        sub_county = SubCounty.objects.create(name="Integration Sub", code="IC-S1", county=county)
        self.facility = Facility.objects.create(name="Integration Facility", code="IF1", sub_county=sub_county)
        self.period = ReportingPeriod.objects.create(year=2026, month=5, start_date=date(2026, 5, 1), end_date=date(2026, 5, 31), due_date=date(2026, 6, 7))
        self.indicator = Indicator.objects.create(code="INT_TOTAL", name="Integration total", unit="visits")
        self.user = get_user_model().objects.create_user(username="integration-user", password="test-pass", email="integration@example.com")
        self.endpoint = IntegrationEndpoint.objects.create(name="Local CSV", system_type=IntegrationEndpoint.SystemType.CSV, direction=IntegrationEndpoint.Direction.OUTBOUND, is_authorized=True, authorized_by=self.user)
        self.mapping = IntegrationMapping.objects.create(endpoint=self.endpoint, indicator=self.indicator, external_code="EXT_TOTAL", external_name="External total")
        self.submission = FacilitySubmission.objects.create(facility=self.facility, period=self.period, created_by=self.user, status=FacilitySubmission.Status.APPROVED)
        FacilityDataValue.objects.create(submission=self.submission, indicator=self.indicator, value=Decimal("12"))

    def test_csv_export_requires_approval_and_records_run(self):
        content, filename, run = export_submission_csv(endpoint=self.endpoint, submission=self.submission, user=self.user)
        self.assertIn("EXT_TOTAL", content)
        self.assertIn(",12.00,", content)
        self.assertTrue(filename.endswith(".csv"))
        self.assertEqual(run.status, IntegrationRun.Status.SUCCEEDED)
        self.assertEqual(run.records_processed, 1)

    def test_csv_export_fails_when_mapping_is_incomplete(self):
        self.mapping.delete()
        with self.assertRaises(IntegrationAdapterError):
            export_submission_csv(endpoint=self.endpoint, submission=self.submission, user=self.user)
        self.assertTrue(IntegrationRun.objects.filter(endpoint=self.endpoint, status=IntegrationRun.Status.FAILED).exists())

    def test_unapproved_submission_cannot_export(self):
        self.submission.status = FacilitySubmission.Status.SUBMITTED
        self.submission.save(update_fields=["status"])
        with self.assertRaises(IntegrationAdapterError):
            export_submission_csv(endpoint=self.endpoint, submission=self.submission, user=self.user)
