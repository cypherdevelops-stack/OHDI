# OpenHealth Data Intelligence (OHDI)

**Product:** OpenHealth Data Intelligence  
**Release track:** Production foundation → controlled health-system pilot  
**Owner:** CyDevs (Cypher-Develops)  
**Tagline:** Turning trusted health data into timely operational action

OHDI is a multi-facility health information management and analytics product for collecting, validating, reviewing, governing, integrating and using aggregate health-service data. It gives health authorities and facility teams a shared operating layer for reporting periods, indicator definitions, quality controls, approval workflows, dashboards, exports, interoperability and operational monitoring.

OHDI is being developed as a real product for accountable deployment. The current codebase is the production foundation and should move through the phased readiness, pilot and scale programme below before it is used for regulated or patient-identifiable workloads.

## Product promise

OHDI is designed to help health systems:

- Establish one governed catalogue of indicators and reporting definitions.
- Collect structured aggregate reports from facilities.
- Catch invalid, incomplete and inconsistent data before it reaches decision-makers.
- Route submissions through transparent review, approval and correction workflows.
- Preserve version history and audit evidence for every important action.
- Connect approved data to external systems through explicit interoperability mappings.
- Give leaders timely, scoped dashboards and operational reports.
- Detect operational failures in imports, backups and integrations before they become silent data loss.

The product deliberately separates data capture, data quality, operational review, governance, interoperability and analytics. That separation is essential for a system that must be trusted by facilities, reviewers, programme managers, auditors and technical operators.

## Current production foundation

The current release includes:

- County → sub-county → facility hierarchy.
- Scoped role-based access for system, county, sub-county, facility and analyst users.
- Monthly reporting periods and facility submissions.
- CSV/XLSX data capture with durable asynchronous import jobs.
- Configurable indicator catalogue and validation rules.
- Governed, versioned data dictionary with source references and approval controls.
- Data-quality assessment for completeness, validity, consistency, timeliness and uniqueness.
- Submission approval, rejection, correction and resubmission versioning.
- Facility, county and sub-county dashboards.
- County Health Operations Centre at `/command-center/` with scoped early-warning alerts and intervention tracking.
- CSV and PDF operational reports.
- Audit events for material data and governance actions.
- Read-only authenticated REST API under `/api/`.
- Integration registry and indicator-to-external-code mappings.
- Approved-submission CSV exchange adapter.
- Monitoring dashboard at `/monitoring/` and health probe at `/healthz/`.
- Import worker, backup command, backup retention and container deployment automation.
- Structured logs, operational alerts and deployment health checks.

### County Health Operations Centre

The command centre turns synthetic aggregate reports into a response workflow. It evaluates medicine stock-outs, late reports, incomplete returns, referral pressure, sharp OPD drops and missing current submissions. Each alert is scoped to the signed-in user's facilities and can be acknowledged, resolved with notes, or linked to an owned intervention with a due date and lifecycle status. The dashboard also summarizes county reporting readiness and critical hotspots.

The rules are illustrative student-project logic, not official KHIS thresholds. Before operational use, replace them with approved county or national definitions, confirm escalation ownership, and add the required privacy, security and service-availability controls.
- Idempotent initial-user bootstrap that creates role-level accounts only when they are missing, without seeding synthetic health data or changing existing passwords.

The foundation is production-oriented, but production use still requires completion of the readiness gates and formal approval described below.

## Technology

- Python 3.10+
- Django 5.2 LTS
- Django REST Framework
- PostgreSQL for deployed environments
- SQLite for local development only
- OpenPyXL for XLSX processing
- ReportLab for PDF reporting
- Whitenoise for static assets
- Gunicorn for WSGI deployment
- Docker Compose for local multi-service operation
- Chart.js for dashboard visualisation

## Local development

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python backend\manage.py migrate
python backend\manage.py seed_demo
python backend\manage.py createsuperuser
python backend\manage.py runserver
```

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python backend/manage.py migrate
python backend/manage.py seed_demo
python backend/manage.py createsuperuser
python backend/manage.py runserver
```

Open `http://127.0.0.1:8000/`.

For asynchronous imports, run a second process:

```bash
python backend/manage.py process_import_jobs --worker --interval 5
```

To initialize a disposable/local OHDI environment with missing role users, demo facilities, indicators, reporting periods, submissions and quality assessments, run:

```bash
python scripts/bootstrap_ohdi.py
```

This reads `.env`, applies migrations, runs the idempotent initial-user bootstrap and seeds synthetic Kenyan healthcare records. The seed includes Nairobi, Turkana, Kisumu and Makueni facilities across public, private and faith-based ownership, with differences in facility level, service volume, medicine stock-outs, referrals, late submissions and incomplete returns. It is safe to rerun and does not reset existing passwords. The generated data is explicitly non-real test data and must not be used for clinical, statutory or operational decisions.

For a local operational check:

```bash
python backend/manage.py check
python backend/manage.py check_operations
python backend/manage.py test core integrations data_management quality
```

## Production deployment baseline

Use PostgreSQL, a strong secret, HTTPS, a managed backup destination and a process supervisor. The Render `Procfile` and included Docker entrypoint run `bootstrap_ohdi` before starting the web process. In the default `synthetic` data mode this applies migrations, creates missing users and populates realistic-looking synthetic facilities, indicators, reporting periods, submissions and quality assessments. Docker Compose defines separate web, import-worker and backup-loop services for a local production-like topology.

Required production controls:

- `DEBUG=False`.
- Strong, rotated `DJANGO_SECRET_KEY`.
- Explicit `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- PostgreSQL through `DATABASE_URL`.
- HTTPS termination and secure cookies.
- A secret manager for integration credentials.
- External, encrypted and tested backup storage.
- Centralized logs and alert delivery.
- A documented incident-response and data-restoration procedure.
- Named system owners for indicators, integrations, security and operations.

Never run the demo seed command or use demo credentials in a production environment.

For a disposable Render/demo environment, keep `OHDI_DATA_MODE=synthetic`. For an actual production database, set `OHDI_DATA_MODE=production`; startup will still apply migrations and create missing configured users, but it will skip synthetic data seeding.

### Initial role accounts on Render

The deployment entrypoint runs `python backend/manage.py ensure_initial_users` after migrations. This command creates the following users only if their usernames do not already exist:

| Role | Default username | Local development password |
|---|---|---|
| System administrator | `ohdi_admin` | `OHDI-Demo-ChangeMe!` |
| County administrator | `county_manager` | `OHDI-Demo-ChangeMe!` |
| Sub-county administrator | `subcounty_manager` | `OHDI-Demo-ChangeMe!` |
| Facility data officer | `facility_officer` | `OHDI-Demo-ChangeMe!` |
| Data analyst | `data_analyst` | `OHDI-Demo-ChangeMe!` |

Local defaults are used only when `DEBUG=True`. On Render, set strong passwords in the service environment using `OHDI_ADMIN_PASSWORD`, `OHDI_COUNTY_MANAGER_PASSWORD`, `OHDI_SUBCOUNTY_MANAGER_PASSWORD`, `OHDI_FACILITY_OFFICER_PASSWORD` and `OHDI_DATA_ANALYST_PASSWORD`. `OHDI_BOOTSTRAP_PASSWORD` is supported as a shared fallback, but unique passwords are strongly recommended. The command never resets an existing user’s password, role or scope, so redeployments are safe and existing accounts remain under administrator control.

Set `OHDI_BOOTSTRAP_USERS=False` to disable this behavior after all required accounts have been established.

## Governance features

### Indicator catalogue and validation

Staff users manage indicators at `/catalogue/`. Each indicator has a stable code, definition metadata, category, unit, required/active status, display order and baseline numeric bounds. Validation rules support ranges, non-negative values, whole numbers, allowed values and cross-indicator comparisons. Error rules block imports; warning rules allow imports but remain visible in quality assessment.

### Governed data dictionary

Staff users manage source-backed definitions at `/data-dictionary/`. Each version captures the official name, definition, purpose, measure type, numerator, denominator, calculation method, inclusion and exclusion criteria, approved disaggregations, data source, reporting frequency, reporting unit, standard reference, source document and effective dates.

Definitions move through draft, active and retired states. Published definitions are immutable; changes are proposed as a new version. A definition cannot be published without the core governance fields and an adopted standard reference. The initial sample catalogue is not an official national definition until the responsible authority supplies and approves the relevant source.

### Submission review

Imported records begin as **Submitted**. Authorized reviewers can approve them or reject them with an actionable reason. Rejected records can be corrected through a new version while the prior version remains preserved. Approved submissions cannot be overwritten for the same facility and reporting period.

### Interoperability

Staff can register CSV, DHIS2, FHIR, REST and SFTP boundaries at `/integrations/`. Endpoints record direction, standard version, ownership, authorization state and secret references. Mappings connect internal indicators to external codes and can apply deterministic numeric transformations. Approved submissions can be exported through the CSV adapter; every exchange is recorded and audited. Connector-specific network adapters must be implemented against an approved external contract, authentication model and data-sharing agreement.

### Operations

Uploads become durable import jobs and are processed by a separate worker. Staff can inspect queue health, failed jobs, integration exchanges, backup freshness and audit activity at `/monitoring/`. Automated probes use `/healthz/`. Backups are created with:

```bash
python backend/manage.py backup_database
```

Configure `OHDI_BACKUP_DIR`, `OHDI_BACKUP_RETENTION_DAYS` and `OHDI_IMPORT_JOB_MAX_ATTEMPTS`. Backups must be copied to an external encrypted destination and periodically restored in a test environment before production sign-off.

## Development phases to a fully functioning system

The dates below are delivery targets, not permission to bypass governance or safety gates. A phase is complete only when its acceptance criteria are met in a representative environment.

### Phase 0 — Product foundation and design authority — completed

Establish the core product, domain model, facility hierarchy, roles, indicator catalogue, validation, data dictionary, review workflow, audit trail, integrations registry, asynchronous imports, monitoring and deployment baseline.

Exit criteria:

- Core workflows run end to end.
- Database migrations are committed and reproducible.
- Automated checks cover the critical data and workflow paths.
- The product has clear ownership boundaries and a documented roadmap.

### Phase 1 — Production readiness — target: 0–3 months

Turn the foundation into a controlled deployable service.

Deliverables:

- Complete security review, dependency scanning, threat modelling and privacy impact assessment.
- Add CI/CD with migration checks, test gates, static analysis and deploy approvals.
- Move secrets to a managed secret store and remove operational secrets from local configuration.
- Configure centralized logs, metrics, alert routing and on-call ownership.
- Implement encrypted off-site backups, restore drills and recovery objectives.
- Add rate limiting, session hardening, CSRF/origin review, upload malware scanning and file lifecycle controls.
- Define retention, deletion, archival, access-review and incident-response policies.
- Complete accessibility, browser, load and failure-mode testing.

Exit criteria: a reproducible production deployment, tested restore, named operational owners, documented runbooks, no unresolved critical security findings and formal approval for a controlled pilot.

### Phase 2 — Controlled facility pilot — target: 3–6 months

Deploy with a small representative group of facilities and real reporting governance, while keeping patient-identifiable data out until the legal and security controls explicitly permit it.

Deliverables:

- Load the authority-approved indicator dictionary and reporting calendar.
- Configure real users, scopes, reviewer roles and escalation paths.
- Complete user acceptance testing with facility officers, reviewers, analysts and administrators.
- Implement the first approved external connector, likely the target authority’s existing aggregate reporting interface.
- Measure import completion, review turnaround, rejection causes, data-quality improvement and support burden.
- Train users and publish operational, privacy and incident-response playbooks.

Exit criteria: pilot facilities complete at least three reporting cycles, critical workflows meet agreed service levels, reconciliation demonstrates data integrity, and the governing authority signs off on expansion.

### Phase 3 — Regional operational system — target: 6–12 months

Expand from pilot to a dependable regional service.

Deliverables:

- Onboard all approved facilities and administrative levels.
- Introduce formal service-level objectives and monthly reliability reviews.
- Optimize PostgreSQL indexes, imports, dashboards and reports for regional volume.
- Add connector monitoring, replay controls and reconciliation reports.
- Add configurable notifications for late, failed, rejected and anomalous submissions.
- Establish a support desk, release calendar, change-control board and regular access reviews.
- Complete disaster-recovery exercise and capacity test.

Exit criteria: the system supports the intended regional reporting population, meets reliability and recovery objectives for three consecutive months, and has an approved operating budget and support model.

### Phase 4 — Interoperable national-scale platform — target: 12–24 months

Scale the product across programmes and jurisdictions without losing definition governance or auditability.

Deliverables:

- Implement approved DHIS2/FHIR/REST/SFTP adapters with contract tests and version negotiation.
- Add organization/tenant isolation where multiple authorities share the platform.
- Introduce event-driven ingestion for high-volume sources and idempotent replay.
- Add data lineage from source submission through transformation, approval, export and dashboard.
- Establish a public interoperability profile and conformance test suite.
- Add multilingual support, accessibility certification and regional hosting options.

Exit criteria: the platform passes national interoperability, security, privacy, performance and operational acceptance testing.

### Phase 5 — Intelligence and ecosystem — target: 24+ months

Use the trusted data foundation to support better planning while keeping human accountability central.

Deliverables:

- Governed analytical warehouse and de-identified research access.
- Benchmarking and equity views across facilities and populations.
- Programme-specific workflows for maternal health, immunization, inpatient care, nutrition and supply chains.
- Partner APIs and a controlled developer ecosystem.

Exit criteria: every intelligence capability has a documented purpose, data lineage, validation method, bias review, human owner and safe-failure path.

## Moonshot ideas

These are intentionally ambitious directions, not current product claims:

- **Health system digital twin:** simulate staffing, supplies, referral demand and reporting interventions before deploying them in the field.
- **Privacy-preserving federation:** allow multiple authorities to learn regional patterns without centralizing sensitive facility-level data.
- **Human-in-the-loop anomaly intelligence:** identify unusual patterns, missing services or probable reporting errors while showing the evidence and requiring an accountable reviewer.
- **Offline-first facility operations:** local encrypted capture that synchronizes safely after connectivity returns, with conflict resolution and a complete audit trail.
- **Universal indicator compiler:** translate an approved indicator definition into validation rules, database contracts, import templates, interoperability mappings and documentation.
- **Natural-language governance assistant:** let authorized users ask why a number changed, which definition governed it, and which source submissions support it—with citations to the audit and lineage records.
- **Interoperability autopilot:** detect changes in external data standards, propose mapping updates and run conformance tests before any production exchange changes.
- **Early-warning operations network:** combine reporting timeliness, service utilization, stock availability and quality signals to identify emerging system stress—not to replace clinical or public-health judgment.
- **Community-facing accountability layer:** publish safe, aggregated service availability and performance information while protecting facility staff, patients and vulnerable populations.
- **Sustainable health-data infrastructure:** provide shared capabilities—identity, terminology, consent, audit, lineage and quality—to multiple health applications instead of building isolated reporting silos.

## Data safety position

OHDI is not a clinical record system and does not provide autonomous diagnosis or treatment recommendations. Patient-identifiable information must not be introduced until a formal legal basis, privacy impact assessment, security architecture, access model, retention policy, incident process and independent review are complete. Aggregate health reporting remains subject to the laws, standards, agreements and governance decisions of the operating jurisdiction.

## Architecture

```text
Users and approved systems
        │
        ├── Web workspace: capture, review, catalogue, dictionary, dashboards
        ├── Authenticated API and integration adapters
        └── Import worker and scheduled operations services
                │
        Django modular application
        ├── accounts          identity, roles and scope
        ├── facilities        organization hierarchy
        ├── data_management   periods, submissions, jobs and values
        ├── quality           validation and assessments
        ├── analytics         scoped decision views
        ├── reports           CSV/PDF outputs
        ├── integrations      mappings and exchange runs
        ├── audit             material action history
        └── core              health, alerts, backups and monitoring
                │
        PostgreSQL + encrypted object/file storage + backup destination
```

## Testing and quality gates

```bash
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py test core integrations data_management quality
python backend/manage.py check_operations
```

Before each production release, run migration checks, security/dependency scans, integration contract tests, backup/restore verification, performance tests and a documented release approval.

## License and stewardship

The software is released under the MIT License. Health data, institutional data, reporting definitions, standards and third-party datasets remain subject to their own rights, agreements and legal restrictions. Production deployment requires accountable stewardship by the operating health authority and its appointed technical, privacy, security and programme owners.
