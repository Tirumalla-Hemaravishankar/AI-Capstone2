# Data Model: Claim Reference Validation and Report

## Reference tables (SQLite)

Created by `seed_reference.py` for demos and tests. Column names are an assumption (spec Assumptions) and are mapped in one place (`reference_db.py`).

### patientDetails

| Column | Type | Notes |
|--------|------|-------|
| `patient_id` | TEXT PRIMARY KEY | Lookup key |
| `name` | TEXT NOT NULL | Compared with `patient.name` |
| `date_of_birth` | TEXT | `YYYY-MM-DD`; compared with `patient.date_of_birth` |
| `gender` | TEXT | Compared with `patient.gender` |

### providerDetails

| Column | Type | Notes |
|--------|------|-------|
| `provider_id` | TEXT PRIMARY KEY | Lookup key |
| `name` | TEXT NOT NULL | Compared with `provider.name` |
| `npi_or_reg_id` | TEXT | Second lookup key; compared with `provider.npi_or_reg_id`. Indexed |
| `specialty` | TEXT | Compared with `provider.specialty` |
| `in_network` | INTEGER | `0` or `1`; compared with `provider.in_network` |
| `street`, `city`, `state`, `postal_code`, `country` | TEXT | Compared with `provider.address.*` |

### policyDetails

| Column | Type | Notes |
|--------|------|-------|
| `policy_number` | TEXT PRIMARY KEY | Lookup key |
| `patient_id` | TEXT NOT NULL | Owner of the policy; must equal the claim's `patient.patient_id` |
| `plan_name`, `insurer_name`, `settlement_mode` | TEXT | Compared with the same-named `patient.policy.*` fields |
| `deductible_remaining` | REAL | Compared with `patient.policy.deductible_remaining` (within 0.01) |
| `copay_percentage` | REAL | Compared with `patient.policy.copay_percentage` (within 0.01) |
| `coverage_start` | TEXT | `YYYY-MM-DD`; service date must not be before it |
| `coverage_end` | TEXT | `YYYY-MM-DD`, or NULL for open-ended; service date must not be after it |

### Field mapping (claim field path to table column)

| Section | Claim field path | Column |
|---------|------------------|--------|
| patient | `patient.name` | `patientDetails.name` |
| patient | `patient.date_of_birth` | `patientDetails.date_of_birth` |
| patient | `patient.gender` | `patientDetails.gender` |
| provider | `provider.name` | `providerDetails.name` |
| provider | `provider.npi_or_reg_id` | `providerDetails.npi_or_reg_id` |
| provider | `provider.specialty` | `providerDetails.specialty` |
| provider | `provider.in_network` | `providerDetails.in_network` |
| provider | `provider.address.street` | `providerDetails.street` |
| provider | `provider.address.city` | `providerDetails.city` |
| provider | `provider.address.state` | `providerDetails.state` |
| provider | `provider.address.postal_code` | `providerDetails.postal_code` |
| provider | `provider.address.country` | `providerDetails.country` |
| policy | `patient.policy.plan_name` | `policyDetails.plan_name` |
| policy | `patient.policy.insurer_name` | `policyDetails.insurer_name` |
| policy | `patient.policy.settlement_mode` | `policyDetails.settlement_mode` |
| policy | `patient.policy.deductible_remaining` | `policyDetails.deductible_remaining` |
| policy | `patient.policy.copay_percentage` | `policyDetails.copay_percentage` |
| policy | `patient.patient_id` (ownership) | `policyDetails.patient_id` |
| policy | `service_date_start` (coverage) | `policyDetails.coverage_start`, `coverage_end` |

## Report models (`validation_models.py`, Pydantic)

### FieldResult

| Field | Type | Notes |
|-------|------|-------|
| `field` | str | Full path, for example `patient.date_of_birth` |
| `status` | `"valid"` \| `"invalid"` \| `"not_provided"` \| `"not_checked"` | |
| `reason` | str \| None | Set when `invalid` |
| `claim_value` | str \| float \| bool \| None | As on the claim |
| `reference_value` | str \| float \| bool \| None | As stored; None when not looked up |

### SectionResult

| Field | Type | Notes |
|-------|------|-------|
| `section` | `"patient"` \| `"provider"` \| `"policy"` | |
| `table` | str | `patientDetails`, `providerDetails` or `policyDetails` |
| `lookup_key` | str | Column used, for example `patient_id` |
| `lookup_value` | str \| None | Value searched for |
| `record_found` | bool | |
| `status` | `"valid"` \| `"invalid"` | Invalid if not found, identifier missing, duplicates, or any field invalid |
| `reason` | str \| None | Set when the section itself failed (not found, identifier missing, duplicate reference records) |
| `fields` | list[FieldResult] | Empty or all `not_checked` when no record was found |

### ClaimValidation

| Field | Type | Notes |
|-------|------|-------|
| `source_file` | str | From `intake.source_file` |
| `claim_id` | str \| None | |
| `sections` | list[SectionResult] | Always three: patient, provider, policy |

### ValidationResponse (output of the Validation Agent)

| Field | Type |
|-------|------|
| `claims` | list[ClaimValidation] |

### ReportField (one item in `valid_fields` or `invalid_fields`)

| Field | Type | Notes |
|-------|------|-------|
| `field` | str | Full path |
| `source` | str | `format` (feature 001 checks) or a table name |
| `reason` | str \| None | Invalid items only |
| `claim_value` | str \| float \| bool \| None | |
| `reference_value` | str \| float \| bool \| None | Reference checks only |

### ClaimReportEntry

| Field | Type | Notes |
|-------|------|-------|
| `source_file` | str | |
| `claim_id` | str \| None | |
| `status` | `"valid"` \| `"invalid"` | Valid only when `invalid_fields` is empty and no section is invalid and the intake status is valid |
| `intake` | IntakeInfo | The feature 001 result (`source_file`, `status`, `problems`) |
| `sections` | list[SectionResult] | patient, provider, policy |
| `valid_fields` | list[ReportField] | |
| `invalid_fields` | list[ReportField] | Includes section-level failures, for example `patient` with reason "patient not found" |

### ValidationReport

| Field | Type | Notes |
|-------|------|-------|
| `generated_at` | str | ISO 8601 date and time |
| `claims_folder` | str | |
| `reference_database` | str | Path, or `:memory:` |
| `totals` | object | `claims_checked`, `valid_claims`, `invalid_claims`, `valid_fields`, `invalid_fields` (all int) |
| `claims` | list[ClaimReportEntry] | |

### Report example (abridged)

```json
{
  "generated_at": "2026-12-14T10:15:00",
  "claims_folder": "C:\\Users\\<user>\\Documents\\claims_intake",
  "reference_database": "data/reference.db",
  "totals": {"claims_checked": 1, "valid_claims": 0, "invalid_claims": 1, "valid_fields": 31, "invalid_fields": 1},
  "claims": [
    {
      "source_file": "claim_001.md",
      "claim_id": "CLM-2026-00001",
      "status": "invalid",
      "intake": {"source_file": "claim_001.md", "status": "valid", "problems": []},
      "sections": [
        {"section": "patient", "table": "patientDetails", "lookup_key": "patient_id", "lookup_value": "PAT-10492",
         "record_found": true, "status": "invalid", "reason": null,
         "fields": [
           {"field": "patient.name", "status": "valid", "reason": null, "claim_value": "Ananya Rao", "reference_value": "Ananya Rao"},
           {"field": "patient.date_of_birth", "status": "invalid", "reason": "does not match reference", "claim_value": "1992-04-22", "reference_value": "1992-04-23"}
         ]}
      ],
      "valid_fields": [{"field": "patient.name", "source": "patientDetails", "reason": null, "claim_value": "Ananya Rao", "reference_value": "Ananya Rao"}],
      "invalid_fields": [{"field": "patient.date_of_birth", "source": "patientDetails", "reason": "does not match reference", "claim_value": "1992-04-22", "reference_value": "1992-04-23"}]
    }
  ]
}
```

## Rules

- **Section reasons** (exact text): `identifier missing`, `patient not found`, `provider not found`, `policy not found`, `duplicate reference records`, `policy belongs to a different patient`, `service date outside coverage period`.
- **Field reasons** (exact text): `does not match reference`, `no value on file`, `reference value is not a valid date`.
- A section failure adds one entry to `invalid_fields` with the section name as the field (`patient`, `provider`, `policy`) and the section reason; its fields are `not_checked`.
- `service date outside coverage period` and `policy belongs to a different patient` are section-level checks on `policy`; they add an `invalid_fields` entry with field `policy.coverage` or `policy.patient_id`, and do not stop the other policy fields from being compared.
- A claim with `intake.status == "invalid"` is still checked against the tables (spec Edge Cases); its format problems appear in `invalid_fields` with source `format`.
- A claim file that failed to convert (`invalid_record`) has no identifiers, so its three sections are `identifier missing`.
