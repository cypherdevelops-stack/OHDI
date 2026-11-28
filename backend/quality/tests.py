from datetime import date
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from facilities.models import County, SubCounty, Facility
from data_management.models import Indicator, ReportingPeriod, FacilitySubmission, FacilityDataValue
from .services import assess_submission

User = get_user_model()

class QualityAssessmentTests(TestCase):
    def setUp(self):
        county = County.objects.create(name="Quality County", code="QC")
        sc = SubCounty.objects.create(name="Quality Sub", code="QC-S1", county=county)
        self.facility = Facility.objects.create(name="Quality Facility", code="QF1", sub_county=sc)
        self.period = ReportingPeriod.objects.create(year=2026, month=1, start_date=date(2026,1,1), end_date=date(2026,1,31), due_date=date(2026,2,7))
        self.user = User.objects.create_user(username="quality-user", password="test-pass")
        specs = [("OPD_TOTAL", "Total"), ("OPD_MALE", "Male"), ("OPD_FEMALE", "Female")]
        self.indicators = {code: Indicator.objects.create(code=code, name=name, minimum_value=0, maximum_value=1000) for code, name in specs}
    def test_consistency_flags_disaggregation_exceeding_total(self):
        sub = FacilitySubmission.objects.create(facility=self.facility, period=self.period, created_by=self.user)
        FacilityDataValue.objects.bulk_create([
            FacilityDataValue(submission=sub, indicator=self.indicators["OPD_TOTAL"], value=100),
            FacilityDataValue(submission=sub, indicator=self.indicators["OPD_MALE"], value=70),
            FacilityDataValue(submission=sub, indicator=self.indicators["OPD_FEMALE"], value=50),
        ])
        assessment = assess_submission(sub, self.user)
        self.assertEqual(assessment.dimensions["consistency"]["score"], 0.0)
        self.assertTrue(any(issue["code"] == "OPD_DISAGGREGATION" for issue in assessment.issues))
        self.assertEqual(assessment.dimensions["accuracy"]["status"], "not_assessed")
