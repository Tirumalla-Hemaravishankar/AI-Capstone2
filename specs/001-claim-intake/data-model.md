# Data Model: Claim Intake Agents

All models are Pydantic models in `src/claims/models.py`. Revised 2026-12-14 for the nested claim schema (spec Clarifications 2026-12-14). Field rules are in the spec's Field Validation Rules table; this file gives types and shape.

## ClaimExtraction (what the LLM fills)

Mirrors the schema's nesting but holds only the fields intake owns. Every field is optional (lists default to empty) and every scalar is a string as written in the document. There are no adjudication, claim `status` or payment totals fields, so the model cannot fill them.

| Model | Fields (all `str | None` unless noted) |
|-------|-----------------------------------------|
| `ClaimExtraction` | `claim_id`, `claim_type`, `submitted_date`, `service_date_start`, `service_date_end`, `currency`, `patient: ExtractedPatient | None`, `provider: ExtractedProvider | None`, `diagnoses: list[ExtractedDiagnosis]`, `line_items: list[ExtractedLineItem]`, `total_billed` |
| `ExtractedPatient` | `patient_id`, `name`, `date_of_birth`, `gender`, `policy: ExtractedPolicy | None` |
| `ExtractedPolicy` | `policy_number`, `plan_name`, `insurer_name`, `settlement_mode`, `deductible_remaining`, `copay_percentage` |
| `ExtractedProvider` | `provider_id`, `name`, `npi_or_reg_id`, `specialty`, `in_network`, `address: ExtractedAddress | None` |
| `ExtractedAddress` | `street`, `city`, `state`, `postal_code`, `country` |
| `ExtractedDiagnosis` | `sequence`, `code_system`, `code`, `description` |
| `ExtractedLineItem` | `line_number`, `service_code_system`, `service_code`, `description`, `quantity`, `unit_charge`, `total_charge`, `diagnosis_pointers: list[str]` |

## ClaimRecord (what the Intake Agent returns)

The full schema, normalized, with `intake` first. Key order in JSON output follows the order below.

| Field | Type | Notes |
|-------|------|-------|
| intake | `IntakeInfo` | `source_file: str`, `status: "valid" | "invalid"`, `problems: list[str]` |
| claim_id | str or None | |
| claim_type | str or None | As written |
| status | str or None | Always `None` from intake (set by Claim Adjudication) |
| submitted_date | str or None | `YYYY-MM-DD` |
| service_date_start | str or None | `YYYY-MM-DD` |
| service_date_end | str or None | `YYYY-MM-DD` |
| currency | str or None | Upper-case ISO 4217 |
| patient | `Patient` or None | `patient_id`, `name`, `date_of_birth` (`YYYY-MM-DD`), `gender`, `policy: Policy | None` |
| patient.policy | `Policy` or None | `policy_number`, `plan_name`, `insurer_name`, `settlement_mode` (str or None); `deductible_remaining`, `copay_percentage` (float or None) |
| provider | `Provider` or None | `provider_id`, `name`, `npi_or_reg_id`, `specialty` (str or None); `in_network` (bool or None); `address: Address | None` |
| provider.address | `Address` or None | `street`, `city`, `state`, `postal_code`, `country` (upper-case ISO 3166 alpha-2) |
| diagnoses | list[`Diagnosis`] | `sequence: int`, `code_system: str` (`ICD-10`), `code: str | None` (upper case), `description: str | None` |
| line_items | list[`LineItem`] | `line_number: int`, `service_code_system: str | None` (`CPT`, `HCPCS`, `OTHER`), `service_code: str | None` (upper case), `description`, `quantity: int | None`, `unit_charge: float | None`, `total_charge: float | None`, `diagnosis_pointers: list[int]`, `adjudication: Adjudication | None` (always `None` from intake) |
| totals | `Totals` | `total_billed: float | None`; `total_allowed`, `total_plan_paid`, `total_patient_responsibility` always `None` from intake |

`Adjudication` (defined now, filled by later agents): `allowed_amount`, `deductible_applied`, `copay_applied`, `plan_paid`, `patient_responsibility` (float or None), `adjustment_reason_codes: list[str]`.

**Normalization rules**

- Placeholder values ("N/A", "unknown", "-" and similar) are treated as missing before any check.
- Dates accept `YYYY-MM-DD`, `MM/DD/YYYY`, `Month D, YYYY` and are stored as `YYYY-MM-DD`.
- Amounts strip currency symbols (`$`, `₹`, `Rs.`, `INR`) and `,` before parsing.
- `diagnoses[].sequence` and `line_items[].line_number` are assigned 1, 2, 3 in document order when missing (research.md section 9).
- A diagnosis without `code_system` is `ICD-10`. A line without `service_code_system` gets `CPT` or `HCPCS` when its code matches that format.
- `status` is `valid` only when `intake.problems` is empty.
- If the file is empty, unreadable or the extractor fails, the record has only `intake` filled (`status = invalid`, one problem with the reason); every other field is `None` or empty, and `totals` has all `None` values.

## IntakeResponse

What the Intake Agent hands to the Output Agent.

| Field | Type | Notes |
|-------|------|-------|
| folder | str | Folder that was read |
| claims | list[ClaimRecord] | One per `.md` file, sorted by file name |
| files_read | int | Number of `.md` files found |
| valid_count | int | Claims with `intake.status == "valid"` |
| invalid_count | int | Claims with `intake.status == "invalid"` |

## Graph State (LangGraph)

`IntakeState` (TypedDict) in `src/claims/graph.py`:

| Key | Type | Set by |
|-----|------|--------|
| folder | str | CLI (input) |
| intake_response | IntakeResponse | `intake` node |
| printed | str | `output` node (the text that was printed) |
