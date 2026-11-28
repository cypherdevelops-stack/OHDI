# OpenHealth Data Intelligence (OHDI)

**Version:** 1.0.0 MVP  
**Developer:** CyDevs (Cypher-Develops)  
**Tagline:** Transforming Health Data into Actionable Intelligence

OHDI is a multi-facility Health Information Management and analytics platform. This starter release provides facility hierarchy management, role-aware access, aggregate health-data imports, configurable indicators, validation and data-quality assessments, dashboards, CSV/PDF reports, an audit trail, a read-only REST API, and synthetic demonstration data.

> **Important:** This is a portfolio MVP, not a certified clinical, EMR, KHIS or national reporting system. It is not ready for production use with identifiable patient data. The demo dataset is synthetic. Do not upload real patient records or confidential facility data.

## What is included

- County → sub-county → facility hierarchy.
- Custom user roles with scoped facility visibility.
- Monthly reporting periods and facility submissions.
- CSV and XLSX import (`indicator_code,value,notes`).
- Data quality checks for completeness, validity, consistency, timeliness and uniqueness. Accuracy is explicitly marked **not independently assessed** because this requires source-register reconciliation.
- County/sub-county/facility dashboard views and facility comparisons.
- CSV and PDF summary exports.
- Audit events for important data actions.
- Read-only authenticated REST API under `/api/`.
- Django admin for controlled configuration.
- Guided indicator catalogue at `/catalogue/` for staff users, including indicator definitions, required status, active status, units, display order and baseline numeric bounds.
- Configurable validation rules for ranges, non-negative values, whole numbers, allowed numeric values and cross-indicator comparisons. Rules can be errors that block imports or warnings that are recorded for review.
- Versioned submission review workflow with approve/reject decisions, mandatory rejection feedback, audit events and correction resubmissions.
- Synthetic demo seeding command and sample import template.
- Automated tests for key data quality and access workflows.

## Technology

- Python 3.10+
- Django 5.2 LTS
- Django REST Framework
- PostgreSQL for hosted deployments; SQLite for local development
- Pandas is intentionally not required: CSV and XLSX import are handled with Python's CSV module and OpenPyXL.
- Chart.js for dashboard charts (loaded from a CDN in the browser).

## Quick start (Windows PowerShell)

A helper script is also available at `scripts/setup_windows.ps1`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python backend\manage.py makemigrations accounts facilities data_management quality audit
python backend\manage.py migrate
python backend\manage.py seed_demo
python backend\manage.py createsuperuser
python backend\manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Quick start (Linux/macOS)

A helper script is also available at `scripts/setup_unix.sh`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python backend/manage.py makemigrations accounts facilities data_management quality audit
python backend/manage.py migrate
python backend/manage.py seed_demo
python backend/manage.py createsuperuser
python backend/manage.py runserver
```

### Demo accounts

`seed_demo` creates these local-only accounts (change the passwords immediately outside a disposable local demo):

| Role | Username | Password |
|---|---|---|
| System administrator | `ohdi_admin` | `OHDI-Demo-ChangeMe!` |
| County administrator | `county_manager` | `OHDI-Demo-ChangeMe!` |
| Sub-county administrator | `subcounty_manager` | `OHDI-Demo-ChangeMe!` |
| Facility data officer | `facility_officer` | `OHDI-Demo-ChangeMe!` |
| Data analyst | `data_analyst` | `OHDI-Demo-ChangeMe!` |

The demo system administrator is created as a local superuser so the admin console is accessible. These are deliberately predictable demo credentials. Never use them in a deployed environment. `seed_demo` is safe to rerun: it updates/creates demo reference data and sample submissions without creating duplicate facility-period submissions.

## First-run notes

This starter generates its initial Django migrations from the included models during setup. After the first `makemigrations` run, commit the generated `migrations/` files to version control so future schema changes can be reviewed and deployed predictably. The helper scripts and container examples generate and apply the initial migrations automatically.


1. Run `makemigrations` once after installing dependencies, then `migrate`.
2. `seed_demo` creates a synthetic county called **Demo County** and facilities whose names are clearly marked as demonstration facilities. The data does not represent real service delivery.
3. The system administrator can use `/admin/` to configure users, facilities, indicators and reporting periods.
4. Log in as `facility_officer` to view a facility-scoped dashboard and submissions. Log in as `county_manager` to view county-wide aggregates.
5. Use `/submissions/import/` to upload a CSV or XLSX file. Choose the facility and reporting month in the form. Required columns: `indicator_code` and `value`; `notes` is optional.

### Indicator catalogue and validation rules

Staff users can open `/catalogue/` from the workspace administration navigation. Use **Add indicator** to define a stable indicator code, description, category, unit, required status, active status, display order and baseline minimum/maximum values. Use **Add validation rule** to add targeted rules to an indicator:

- **Range**: an additional lower and/or upper bound.
- **Non-negative**: rejects values below zero.
- **Whole number**: rejects decimal values for count-style indicators.
- **Allowed list**: accepts only configured numeric values.
- **Compare**: compares an indicator with another indicator using `≤`, `≥`, `<`, `>` or `=`.

Errors block an import. Warnings allow the import but appear in the submission quality assessment. Required indicators feed completeness scoring, while configured comparison rules feed consistency scoring. The Django admin also exposes the same models at `/admin/` for bulk and advanced administration.

## Import file format

```csv
indicator_code,value,notes
OPD_TOTAL,1200,All outpatient visits
OPD_MALE,680,
OPD_FEMALE,520,
IPD_ADMISSIONS,140,
IPD_DISCHARGES,132,
IPD_BED_DAYS,670,
ANC_1ST_VISIT,85,
ANC_4TH_VISIT,48,
IMMUNISATION_PENTA3,73,
```

Use the template in `frontend/static/sample_data/facility_monthly_template.csv`. Values are aggregate counts. Each indicator code may appear only once per submission. The system deliberately does not infer patient-level information.

## Data-quality interpretation

- **Completeness:** required indicators supplied / required indicators configured.
- **Validity:** values within the configured minimum and maximum bounds.
- **Consistency:** configured cross-indicator checks, including OPD total ≥ male + female where all three are supplied.
- **Timeliness:** submission date compared with the reporting period's configured due date (default: 7 days after month-end).
- **Uniqueness:** duplicate indicator codes within an upload are rejected; database uniqueness constraints prevent duplicate indicator values and duplicate facility-period submissions.
- **Accuracy:** shown as *Not assessed*. Plausibility checks cannot prove source accuracy; reconciliation against source registers or an authorised source system is required.

The overall score averages only the dimensions that can be assessed for that submission. It is a prototype indicator, not an official national data-quality score.

### Submission review and resubmission workflow

Imported submissions start as **Submitted** and are visible to authorised reviewers. Staff reviewers can approve a submission or reject it with a required actionable reason. A rejected current submission can be corrected through the normal import screen; the correction is stored as the next version and the rejected version remains preserved in the version history. Approved submissions cannot be overwritten or resubmitted for the same facility and reporting period. The submissions list shows current versions by default and provides a version-history view for auditability.

## Architecture

```text
Browser
  └── Django templates + Chart.js
        └── Django application (modular monolith)
              ├── accounts       authentication and roles
              ├── facilities     county/sub-county/facility registry
              ├── data_management reporting periods, submissions and values
              ├── quality        validation and data-quality assessments
              ├── analytics      scoped dashboard queries
              ├── reports        CSV/PDF exports
              ├── audit          action history
              └── api            authenticated, read-only REST endpoints
                    └── PostgreSQL / SQLite
```

## API endpoints

All API endpoints require an authenticated session or token (session authentication is enabled for the MVP). The API is read-only in this release.

- `GET /api/facilities/`
- `GET /api/submissions/`
- `GET /api/data-values/`

The API uses the same user data-scope rules as the web interface. API write operations are intentionally disabled until a formal API ingestion and governance workflow is designed.

## Tests and quality checks

```bash
python backend/manage.py check
python backend/manage.py test
```

## Deployment checklist

Before any shared or production deployment:

- Set `DEBUG=False` and a strong `SECRET_KEY`.
- Set `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Use PostgreSQL and configure `DATABASE_URL`.
- Serve HTTPS and configure secure cookies.
- Configure a proper static-file/CDN strategy and backups.
- Remove or disable demo accounts and demo data.
- Conduct a privacy impact assessment and security review.
- Establish lawful purpose, data-sharing agreements, retention rules and access policies.
- Obtain appropriate approvals before connecting to KHIS or any external health information system.
- Do not use patient-identifiable information in this portfolio MVP.

## Known MVP limitations

- Facility, user and indicator configuration is performed through Django admin.
- The dashboard is intended for demonstration-scale datasets; large-scale analytics will require query optimisation and possibly asynchronous processing.
- The PDF report is a simple operational summary, not an approved statutory report template.
- No live KHIS, EMR, HMIS, FHIR or county system integration is included.
- No offline-first synchronisation, clinical decision support or patient-level record management is included.
- Accuracy is not automatically certified by the application.

## Suggested next milestones

1. Add a guided indicator catalogue and configurable validation-rule interface.
2. Add approval/rejection workflows and resubmission versioning.
3. Add a data dictionary aligned to the exact reporting definitions adopted by the intended users.
4. Add authorised integration adapters and interoperability mapping.
5. Add asynchronous imports, monitoring, backups and deployment automation.

## License

MIT for the starter code. See `LICENSE`. Health data, institutional data and any third-party datasets remain subject to their own rights and legal requirements.
