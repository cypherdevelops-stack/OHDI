"""Seed a small, deliberately imperfect Kenyan healthcare data set.

This is synthetic demonstration data for a student project. The variation is
intentional: facility level, ownership, geography, reporting timeliness and
data completeness are not uniform in a real health system.
"""

from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from facilities.models import County, Facility, SubCounty
from data_management.models import FacilityDataValue, FacilitySubmission, Indicator, ReportingPeriod
from quality.services import assess_submission
from quality.anomaly_detector import scan_all_anomalies
from command_center.services import generate_operational_alerts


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
    ("FACILITY_DELIVERIES", "Deliveries conducted in facility", "Maternal health", "deliveries", True, 0, 20000),
    ("PNC_48H", "Mothers receiving PNC within 48 hours", "Maternal health", "mothers", True, 0, 20000),
    ("IMMUNISATION_PENTA3", "Penta 3 doses", "Immunisation", "doses", True, 0, 50000),
    ("REFERRALS_OUT", "Referrals sent to another facility", "Referral", "referrals", True, 0, 10000),
    ("ESSENTIAL_MEDICINE_STOCKOUT_DAYS", "Days with an essential medicine stock-out", "Supply chain", "days", False, 0, 31),
    ("COMMUNITY_HEALTH_VISITS", "Community health unit household visits", "Community health", "visits", False, 0, 50000),
    ("MALARIA_CASES", "Suspected malaria cases", "Disease surveillance", "cases", True, 0, 100000),
    ("DIARRHOEA_CASES", "Acute watery diarrhoea cases", "Disease surveillance", "cases", True, 0, 100000),
]

COUNTIES = {
    "NBI": ("Nairobi", [("Kibra", "NBI-KIB"), ("Embakasi", "NBI-EMB")]),
    "TRK": ("Turkana", [("Turkana Central", "TRK-CEN"), ("Loima", "TRK-LOI")]),
    "KSM": ("Kisumu", [("Kisumu East", "KSM-EAS"), ("Nyakach", "KSM-NYK")]),
    "MKU": ("Makueni", [("Makueni", "MKU-MAK"), ("Kaiti", "MKU-KAI")]),
}

FACILITIES = [
    # name, code, county, sub-county, level, ownership, typical monthly OPD
    ("Mbagathi County Referral Hospital", "NBI-F001", "NBI", "Kibra", "5", "PUBLIC", 5600),
    ("Kibera South Health Centre", "NBI-F002", "NBI", "Kibra", "3", "PUBLIC", 1850),
    ("Eastlands Community Nursing Home", "NBI-F003", "NBI", "Embakasi", "4", "PRIVATE", 980),
    ("Lodwar County Referral Hospital", "TRK-F001", "TRK", "Turkana Central", "4", "PUBLIC", 1320),
    ("Lokichar Dispensary", "TRK-F002", "TRK", "Loima", "2", "PUBLIC", 310),
    ("Kakuma Mission Hospital", "TRK-F003", "TRK", "Turkana Central", "4", "FAITH_BASED", 760),
    ("Jaramogi Oginga Odinga Teaching Hospital", "KSM-F001", "KSM", "Kisumu East", "6", "PUBLIC", 6200),
    ("Nyakach Sub-County Hospital", "KSM-F002", "KSM", "Nyakach", "4", "PUBLIC", 1120),
    ("Ahero Mission Health Centre", "KSM-F003", "KSM", "Nyakach", "3", "FAITH_BASED", 640),
    ("Makueni County Referral Hospital", "MKU-F001", "MKU", "Makueni", "5", "PUBLIC", 2950),
    ("Kaiti Health Centre", "MKU-F002", "MKU", "Kaiti", "3", "PUBLIC", 720),
    ("Wote Medical Clinic", "MKU-F003", "MKU", "Makueni", "3", "PRIVATE", 430),
]

# Add a credible network of smaller facilities so county-level trends have
# enough longitudinal breadth for anomaly detection. Codes are synthetic.
for county_code, (_, county_subcounties) in COUNTIES.items():
    for subcounty_name, _ in county_subcounties:
        for number in range(1, 5):
            level = "2" if number in {1, 2} else "3"
            ownership = ["PUBLIC", "PUBLIC", "FAITH_BASED", "PRIVATE"][number - 1]
            base = 190 + number * 75 + (20 if county_code in {"NBI", "KSM"} else 0)
            FACILITIES.append((f"{subcounty_name} Community Facility {number}", f"{county_code}-{subcounty_name[:2].upper()}-{number:02d}", county_code, subcounty_name, level, ownership, base))


class Command(BaseCommand):
    help = "Create synthetic Kenyan facilities, indicators and imperfect monthly reports."

    def handle(self, *args, **options):
        subcounties = {}
        counties = {}
        for county_code, (county_name, specs) in COUNTIES.items():
            county, _ = County.objects.get_or_create(code=county_code, defaults={"name": county_name})
            counties[county_code] = county
            for subcounty_name, subcounty_code in specs:
                subcounties[(county_code, subcounty_name)], _ = SubCounty.objects.get_or_create(
                    code=subcounty_code, defaults={"name": subcounty_name, "county": county}
                )

        facilities = []
        for name, code, county_code, subcounty_name, level, ownership, _ in FACILITIES:
            facility, _ = Facility.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "sub_county": subcounties[(county_code, subcounty_name)],
                    "level": level,
                    "ownership": ownership,
                },
            )
            facilities.append(facility)

        for order, (code, name, category, unit, required, minimum, maximum) in enumerate(INDICATORS, 1):
            Indicator.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "category": category,
                    "unit": unit,
                    "is_required": required,
                    "minimum_value": Decimal(str(minimum)),
                    "maximum_value": Decimal(str(maximum)),
                    "display_order": order,
                    "description": "Synthetic Kenyan county-level demonstration indicator; confirm against the approved KHIS data dictionary before operational use.",
                },
            )

        today = timezone.localdate()
        months = []
        year, month = today.year, today.month
        for _ in range(15):
            months.append((year, month))
            month -= 1
            if month == 0:
                month, year = 12, year - 1
        indicators = {item.code: item for item in Indicator.objects.filter(code__in=[row[0] for row in INDICATORS])}

        for facility_index, facility in enumerate(facilities):
            _, _, county_code, _, level, ownership, typical_opd = FACILITIES[facility_index]
            for period_index, (period_year, period_month) in enumerate(reversed(months)):
                period, _ = ReportingPeriod.get_or_create_month(period_year, period_month)
                submission, created = FacilitySubmission.objects.get_or_create(
                    facility=facility,
                    period=period,
                    defaults={
                        "status": FacilitySubmission.Status.REJECTED if facility.code == "NBI-F002" and period_index == 14 else (FacilitySubmission.Status.APPROVED if period_index % 4 == 0 else FacilitySubmission.Status.SUBMITTED),
                        "source_filename": f"kenya_synthetic_{facility.code}_{period_year}_{period_month:02d}.csv",
                        "notes": "Synthetic student-project record. Patterns illustrate uneven access, reporting delays and occasional incomplete facility returns; no patient is represented.",
                        "submitted_at": timezone.make_aware(datetime.combine(period.due_date + timedelta(days=((12 if facility.code == "NBI-F002" and period_index >= 13 else (facility_index % 5) * 3) - 2)), datetime.min.time())),
                        "review_notes": "Synthetic late return rejected for correction: attendance total did not reconcile with the facility register." if facility.code == "NBI-F002" and period_index == 14 else "",
                    },
                )
                if not created:
                    continue

                scale = 1.0 - (period_index * 0.06) + ((facility_index % 3) * 0.04)
                if county_code == "TRK":
                    scale *= 0.82
                if ownership == "PRIVATE":
                    scale *= 0.72
                if period_index >= 13 and facility.code == "NBI-F002":
                    scale *= 0.68
                opd = max(35, int(typical_opd * scale))
                male = int(opd * (0.44 + (facility_index % 3) * 0.02))
                values = {
                    "OPD_TOTAL": opd,
                    "OPD_MALE": male,
                    "OPD_FEMALE": opd - male,
                    "IPD_ADMISSIONS": max(0, int(opd * (0.018 if level in {"2", "3"} else 0.045))),
                    "IPD_DISCHARGES": max(0, int(opd * (0.016 if level in {"2", "3"} else 0.041))),
                    "IPD_BED_DAYS": max(0, int(opd * (0.09 if level in {"2", "3"} else 0.31))),
                    "ANC_1ST_VISIT": max(6, int(opd * 0.055)),
                    "ANC_4TH_VISIT": max(3, int(opd * 0.025)),
                    "FACILITY_DELIVERIES": max(2, int(opd * (0.012 if level == "2" else 0.028))),
                    "PNC_48H": max(1, int(opd * 0.021)),
                    "IMMUNISATION_PENTA3": max(4, int(opd * (0.018 if county_code == "TRK" else 0.03))),
                    "REFERRALS_OUT": max(1, int(opd * (0.012 if level in {"2", "3"} else 0.006))),
                    "ESSENTIAL_MEDICINE_STOCKOUT_DAYS": (4 + facility_index * 2 + period_index) if county_code == "TRK" else (facility_index + period_index) % 9,
                    "COMMUNITY_HEALTH_VISITS": max(12, int(opd * 0.16)),
                    "MALARIA_CASES": max(4, int(opd * (0.035 if county_code not in {"KSM", "TRK"} else (0.11 if period_index >= 13 else 0.04)))),
                    "DIARRHOEA_CASES": max(2, int(opd * (0.018 if county_code not in {"KSM", "TRK"} else (0.065 if period_index >= 13 else 0.022)))),
                }

                if county_code == "MKU" and level in {"2", "3"} and period_index >= 12:
                    values["ESSENTIAL_MEDICINE_STOCKOUT_DAYS"] = 12 + (facility_index % 3)

                if facility.level == "2" or (facility_index + period_index) % 7 == 0:
                    values.pop("COMMUNITY_HEALTH_VISITS", None)
                if county_code == "TRK" and period_index == 1:
                    values.pop("ANC_4TH_VISIT", None)
                FacilityDataValue.objects.bulk_create([
                    FacilityDataValue(submission=submission, indicator=indicators[code], value=Decimal(str(value)))
                    for code, value in values.items()
                ])
                assess_submission(submission)

        demo_password = "OHDI-Demo-ChangeMe!"
        user_specs = [
            ("ohdi_admin", User.Role.SYSTEM_ADMIN, None, None, None),
            ("county_manager", User.Role.COUNTY_ADMIN, counties["NBI"], None, None),
            ("turkana_manager", User.Role.COUNTY_ADMIN, counties["TRK"], None, None),
            ("subcounty_manager", User.Role.SUBCOUNTY_ADMIN, counties["KSM"], subcounties[("KSM", "Nyakach")], None),
            ("facility_officer", User.Role.DATA_OFFICER, counties["TRK"], subcounties[("TRK", "Loima")], facilities[4]),
            ("data_analyst", User.Role.DATA_ANALYST, counties["NBI"], None, None),
        ]
        for username, role, county, subcounty, facility in user_specs:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"role": role, "county": county, "sub_county": subcounty, "facility": facility, "is_staff": role == User.Role.SYSTEM_ADMIN, "is_superuser": role == User.Role.SYSTEM_ADMIN},
            )
            if created:
                user.set_password(demo_password)
                user.save()
            else:
                user.role, user.county, user.sub_county, user.facility = role, county, subcounty, facility
                user.save(update_fields=["role", "county", "sub_county", "facility"])

        generated_alerts = generate_operational_alerts()
        anomaly_alerts = scan_all_anomalies()
        self.stdout.write(self.style.SUCCESS(f"Kenya synthetic data ready: {len(facilities)} facilities, {len(INDICATORS)} indicators, 15 reporting months."))
        self.stdout.write(f"Command centre seeded {generated_alerts.count()} current operational alerts for demonstration.")
        self.stdout.write(f"Anomaly scanner detected {len(anomaly_alerts)} statistical and early-warning alerts.")
        self.stdout.write("All records are generated test data; no real patient or facility is represented.")
