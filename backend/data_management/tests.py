from decimal import Decimal

from django.test import TestCase, SimpleTestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from .importers import read_upload, ImportFormatError
from .models import DataDictionaryEntry, Indicator, ValidationRule
from .models import ReportingPeriod
from .services import enqueue_import_job, import_facility_submission, process_import_job, review_submission
from .exceptions import SubmissionImportError
from .validation import validate_values

class CSVImportTests(SimpleTestCase):
    def test_reads_csv_rows(self):
        upload = SimpleUploadedFile("data.csv", b"indicator_code,value,notes\nOPD_TOTAL,25,visits\n")
        rows = read_upload(upload)
        self.assertEqual(rows[0]["indicator_code"], "OPD_TOTAL")
        self.assertEqual(str(rows[0]["value"]), "25")
    def test_duplicate_indicator_is_rejected(self):
        upload = SimpleUploadedFile("data.csv", b"indicator_code,value\nOPD_TOTAL,25\nOPD_TOTAL,30\n")
        with self.assertRaises(ImportFormatError):
            read_upload(upload)


class ConfigurableValidationTests(TestCase):
    def setUp(self):
        self.total = Indicator.objects.create(code="TOTAL", name="Total", minimum_value=0, maximum_value=1000)
        self.male = Indicator.objects.create(code="MALE", name="Male", minimum_value=0, maximum_value=1000)
        ValidationRule.objects.create(
            indicator=self.male, name="Male cannot exceed total", rule_type=ValidationRule.RuleType.COMPARE,
            comparison_indicator=self.total, comparison_operator=ValidationRule.ComparisonOperator.LTE,
        )

    def test_comparison_rule_returns_consistency_issue(self):
        issues = validate_values({"TOTAL": 10, "MALE": 12}, indicators=[self.total, self.male])
        self.assertEqual(issues[0]["dimension"], "consistency")

    def test_whole_number_rule_returns_validity_issue(self):
        ValidationRule.objects.create(indicator=self.total, name="Whole number", rule_type=ValidationRule.RuleType.INTEGER)
        issues = validate_values({"TOTAL": Decimal("10.5")}, indicators=[self.total])
        self.assertTrue(any(issue["code"] == "TOTAL" for issue in issues))


class SubmissionWorkflowTests(TestCase):
    def setUp(self):
        from datetime import date
        from facilities.models import County, SubCounty, Facility

        county = County.objects.create(name="Workflow County", code="WC")
        sub_county = SubCounty.objects.create(name="Workflow Sub", code="WC-S1", county=county)
        self.facility = Facility.objects.create(name="Workflow Facility", code="WF1", sub_county=sub_county)
        self.period = ReportingPeriod.objects.create(year=2026, month=3, start_date=date(2026, 3, 1), end_date=date(2026, 3, 31), due_date=date(2026, 4, 7))
        self.indicator = Indicator.objects.create(code="WF_TOTAL", name="Workflow total", minimum_value=0, maximum_value=1000)
        self.submitter = self._user("workflow-submitter")
        self.reviewer = self._user("workflow-reviewer")
        self.reviewer.is_staff = True
        self.reviewer.save(update_fields=["is_staff"])

    def _user(self, username):
        from django.contrib.auth import get_user_model
        return get_user_model().objects.create_user(username=username, password="test-pass", email=f"{username}@example.com")

    def _upload(self, value):
        return SimpleUploadedFile("workflow.csv", f"indicator_code,value\nWF_TOTAL,{value}\n".encode())

    def test_rejection_and_resubmission_preserve_versions(self):
        first, _ = import_facility_submission(user=self.submitter, facility=self.facility, year=2026, month=3, upload=self._upload(10))
        review_submission(reviewer=self.reviewer, submission=first, decision=first.Status.REJECTED, review_notes="Please correct the reported total.")
        second, _ = import_facility_submission(user=self.submitter, facility=self.facility, year=2026, month=3, upload=self._upload(12))
        self.assertEqual(second.version, 2)
        self.assertEqual(second.supersedes_id, first.pk)
        first.refresh_from_db()
        self.assertFalse(first.is_current)
        self.assertTrue(second.is_current)
        review_submission(reviewer=self.reviewer, submission=second, decision=second.Status.APPROVED)
        self.assertEqual(second.refresh_from_db(), None)
        self.assertEqual(second.status, second.Status.APPROVED)

    def test_rejection_requires_actionable_reason(self):
        submission, _ = import_facility_submission(user=self.submitter, facility=self.facility, year=2026, month=3, upload=self._upload(10))
        with self.assertRaises(SubmissionImportError):
            review_submission(reviewer=self.reviewer, submission=submission, decision=submission.Status.REJECTED)

    def test_import_job_is_persisted_and_processed(self):
        job = enqueue_import_job(user=self.submitter, facility=self.facility, year=2026, month=3, upload=self._upload(10))
        self.assertEqual(job.status, job.Status.QUEUED)
        processed = process_import_job(job.pk)
        self.assertEqual(processed.status, processed.Status.SUCCEEDED)
        self.assertIsNotNone(processed.submission_id)


class DataDictionaryWorkflowTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.indicator = Indicator.objects.create(code="DICT_TOTAL", name="Dictionary total")
        self.user = get_user_model().objects.create_user(username="dictionary-admin", password="test-pass", email="dictionary@example.com", is_staff=True)

    def _entry(self, version=1):
        return DataDictionaryEntry.objects.create(
            indicator=self.indicator,
            version=version,
            official_name="Official dictionary total",
            definition="The total number recorded under the approved reporting definition.",
            purpose="Operational monitoring.",
            measure_type=DataDictionaryEntry.MeasureType.COUNT,
            inclusion_criteria="Include all eligible records in the reporting period.",
            exclusion_criteria="Exclude duplicates and cancelled records.",
            disaggregations="sex, age group",
            data_source="Facility register",
            reporting_frequency="Monthly",
            reporting_unit="Facility",
            standard_reference="Approved reporting standard v1.0",
            effective_from="2026-01-01",
            created_by=self.user,
        )

    def test_staff_can_publish_definition_and_create_next_version(self):
        entry = self._entry()
        self.client.force_login(self.user)
        response = self.client.post(f"/data-dictionary/{entry.pk}/publish/")
        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertEqual(entry.status, DataDictionaryEntry.Status.ACTIVE)
        self.assertTrue(entry.is_current)

        response = self.client.get(f"/data-dictionary/{entry.pk}/new-version/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(DataDictionaryEntry.objects.filter(indicator=self.indicator, version=2, status=DataDictionaryEntry.Status.DRAFT).exists())

    def test_dictionary_is_staff_only(self):
        response = self.client.get("/data-dictionary/")
        self.assertEqual(response.status_code, 302)
