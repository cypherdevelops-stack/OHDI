# Initial indicator catalogue and governance workflow

The synthetic seed catalogue is illustrative. Before operational use, align every definition, denominator, disaggregation, reporting frequency and exclusion with the relevant approved national or county data dictionary.

| Code | Name | Category | Unit |
|---|---|---|---|
| OPD_TOTAL | Outpatient visits – total | Outpatient | visits |
| OPD_MALE | Outpatient visits – male | Outpatient | visits |
| OPD_FEMALE | Outpatient visits – female | Outpatient | visits |
| IPD_ADMISSIONS | Inpatient admissions | Inpatient | admissions |
| IPD_DISCHARGES | Inpatient discharges | Inpatient | discharges |
| IPD_BED_DAYS | Inpatient bed days | Inpatient | bed days |
| ANC_1ST_VISIT | ANC first visits | Maternal health | visits |
| ANC_4TH_VISIT | ANC fourth visits | Maternal health | visits |
| IMMUNISATION_PENTA3 | Penta 3 doses | Immunisation | doses |

These codes and names are sample portfolio definitions, not a claim that they reproduce a current KHIS form or official indicator dictionary.

## Application data dictionary

The application provides a staff-only, versioned data dictionary at `/data-dictionary/`. Each indicator can have draft, active and retired definition versions. A definition must capture the official name, reporting definition, inclusion and exclusion criteria, approved disaggregations, data source, reporting frequency, reporting unit, effective date and adopted standard reference before it can be published.

Published definitions are immutable. To change an approved definition, create a new version, update it against the controlling national, county or institutional source, and publish it. Publishing retires the previous active version and records the approving user and timestamp. The `standard_reference` and `source_document_url` fields are intentionally explicit so the synthetic starter catalogue cannot be mistaken for an officially adopted definition without source evidence.
