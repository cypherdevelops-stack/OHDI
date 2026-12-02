# Project structure

```text
OpenHealth_Data_Intelligence_MVP/
├── backend/
│   ├── accounts/             Custom user model and role assignments
│   ├── analytics/            Scoped dashboard and indicator aggregations
│   ├── api/                  Authenticated read-only REST API
│   ├── audit/                Audit-event model and recording helper
│   ├── config/               Django settings, URL routing, WSGI and ASGI
│   ├── core/                 Landing page and dashboard controller
│   ├── command_center/       Scoped operational alerts and intervention workflow
│   ├── data_management/      Reporting periods, indicators, submissions,
│   │   ├── management/commands/  Synthetic demo data seeder
│   │   └── importers.py      CSV/XLSX parsing and validation
│   ├── facilities/           County, sub-county and facility registry
│   ├── quality/              Data-quality model and assessment service
│   ├── reports/              CSV and PDF report exports
│   └── manage.py
├── frontend/
│   ├── static/               CSS and sample import template
│   └── templates/            Shared and module-specific HTML templates
├── assets/
│   └── database/             Local SQLite database (db.sqlite3)
├── docs/                     Technical notes and project documentation
├── tests are defined beside their owning apps
├── requirements.txt
└── README.md
```

## Data model overview

- `County` has many `SubCounty` records.
- `SubCounty` has many `Facility` records.
- `User` may be scoped to a county, sub-county or facility and receives a role.
- `ReportingPeriod` identifies one calendar month.
- `FacilitySubmission` links one facility to one reporting period (unique pair).
- `HealthAlert` records a facility-level operational signal and its lifecycle; `Intervention` records the accountable response action.
- `FacilityDataValue` links a submission to one indicator (unique pair).
- `QualityAssessment` stores a transparent, dimension-by-dimension assessment.
- `AuditEvent` records important data operations.

## Security boundaries

Facility visibility is centralised in `facilities/access.py`. Web views and API viewsets use this helper. A user with a missing scope receives an empty facility queryset (fail-closed behaviour). Django admin is intended for trusted platform administrators only; configure staff and superuser privileges carefully.
