from datetime import date
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from facilities.models import County, SubCounty, Facility
from data_management.models import Indicator, ReportingPeriod, FacilitySubmission, FacilityDataValue
from quality.services import assess_submission

User = get_user_model()

INDICATORS = [
    ("OPD_TOTAL", "Outpatient visits – total", "Outpatient", "visits", True, 0, 100000),
    ("OPD_MALE", "Outpatient visits – male", "Outpatient", "visits", True, 0, 100000),
    ("OPD_FEMALE", "Outpatient visits – female", "Outpatient", "visits", True, 0, 100000),
    ("IPD_ADMISSIONS", "Inpatient admissions", "Inpatient", "admissions", True, 0, 50000),
    ("IPD_DISCHARGES", "Inpatient discharges", "Inpatient", "discharges", True, 0, 50000),
    ("IPD_BED_DAYS", "Inpatient bed days", "Inpatient", "bed days", True, 0, 100000),
    ("ANC_1ST_VISIT", "ANC first visits", "Maternal health", "visits", True, 0, 20000),
    ("ANC_4TH_VISIT", "ANC fourth visits", "Maternal health", "visits", True, 0, 20000),
    ("IMMUNISATION_PENTA3", "Penta 3 doses", "Immunisation", "doses", True, 0, 50000),
]

class Command(BaseCommand):
    help = "Create synthetic OHDI demonstration facilities, users, indicators and monthly submissions."

    def handle(self, *args, **options):
        county, _ = County.objects.get_or_create(code="DMC", defaults={"name": "Demo County"})
        subcounty_specs = [("Central Demo Sub-county", "DMC-SC1"), ("North Demo Sub-county", "DMC-SC2"), ("South Demo Sub-county", "DMC-SC3")]
        subcounties = []
        for name, code in subcounty_specs:
            obj, _ = SubCounty.objects.get_or_create(code=code, defaults={"name": name, "county": county})
            subcounties.append(obj)
        facilities = []
        specs = [
            ("Demo County Referral Hospital", "DMC-F001", 4, 0),
            ("Central Demo Health Centre", "DMC-F002", 3, 0),
            ("Market View Demo Dispensary", "DMC-F003", 2, 0),
            ("North Ridge Demo Health Centre", "DMC-F004", 3, 1),
            ("Riverbend Demo Dispensary", "DMC-F005", 2, 1),
            ("South Plains Demo Health Centre", "DMC-F006", 3, 2),
        ]
        for name, code, level, sc_index in specs:
            facility, _ = Facility.objects.get_or_create(code=code, defaults={"name": name, "sub_county": subcounties[sc_index], "level": str(level), "ownership": Facility.Ownership.PUBLIC})
            facilities.append(facility)
        for code, name, category, unit, required, minimum, maximum in INDICATORS:
            Indicator.objects.update_or_create(code=code, defaults={"name": name, "category": category, "unit": unit, "is_required": required, "minimum_value": Decimal(str(minimum)), "maximum_value": Decimal(str(maximum))})
        # Seed two recent periods for repeatable charting.
        today = timezone.localdate()
        months = []
        year, month = today.year, today.month
        for _ in range(2):
            months.append((year, month))
            month -= 1
            if month == 0: month, year = 12, year - 1
        indicators = {obj.code: obj for obj in Indicator.objects.filter(is_active=True)}
        for f_index, facility in enumerate(facilities):
            for p_index, (p_year, p_month) in enumerate(reversed(months)):
                period, _ = ReportingPeriod.get_or_create_month(p_year, p_month)
                submission, created = FacilitySubmission.objects.get_or_create(
                    facility=facility, period=period,
                    defaults={"status": FacilitySubmission.Status.SUBMITTED, "source_filename": "synthetic_demo_seed.csv", "notes": "Synthetic demonstration data; not a real facility report."},
                )
                if created:
                    base = 450 + f_index * 90 + p_index * 18
                    values = {
                        "OPD_TOTAL": base, "OPD_MALE": int(base * 0.47), "OPD_FEMALE": base - int(base * 0.47),
                        "IPD_ADMISSIONS": 35 + f_index * 8, "IPD_DISCHARGES": 32 + f_index * 7,
                        "IPD_BED_DAYS": 180 + f_index * 42, "ANC_1ST_VISIT": 22 + f_index * 4,
                        "ANC_4TH_VISIT": 13 + f_index * 3, "IMMUNISATION_PENTA3": 28 + f_index * 5,
                    }
                    FacilityDataValue.objects.bulk_create([
                        FacilityDataValue(submission=submission, indicator=indicators[k], value=Decimal(str(v))) for k, v in values.items()
                    ])
                    assess_submission(submission)
        # Create local demonstration users; never depend on these defaults in a deployed environment.
        demo_password = "OHDI-Demo-ChangeMe!"
        user_specs = [
            ("ohdi_admin", User.Role.SYSTEM_ADMIN, None, None, None),
            ("county_manager", User.Role.COUNTY_ADMIN, county, None, None),
            ("subcounty_manager", User.Role.SUBCOUNTY_ADMIN, county, subcounties[0], None),
            ("facility_officer", User.Role.DATA_OFFICER, county, subcounties[0], facilities[1]),
            ("data_analyst", User.Role.DATA_ANALYST, county, None, None),
        ]
        for username, role, user_county, subcounty, facility in user_specs:
            user, created = User.objects.get_or_create(username=username, defaults={"role": role, "county": user_county, "sub_county": subcounty, "facility": facility, "is_staff": role == User.Role.SYSTEM_ADMIN, "is_superuser": role == User.Role.SYSTEM_ADMIN})
            if created:
                user.set_password(demo_password)
                user.save()
            else:
                user.role, user.county, user.sub_county, user.facility = role, user_county, subcounty, facility
                if role == User.Role.SYSTEM_ADMIN:
                    user.is_staff = True
                    user.is_superuser = True
                user.save(update_fields=["role", "county", "sub_county", "facility", "is_staff", "is_superuser"])
        self.stdout.write(self.style.SUCCESS(f"OHDI demo data ready: {len(facilities)} facilities, {Indicator.objects.count()} indicators."))
        self.stdout.write("Demo password for newly created users: OHDI-Demo-ChangeMe!")
