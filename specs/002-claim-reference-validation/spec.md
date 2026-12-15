# Feature Specification: Claim Reference Validation and Report

**Feature Branch**: `002-claim-reference-validation`

**Created**: 2026-12-14

**Status**: Draft

**Input**: User description: "Create an agent which will read the md files from folder `C:\Users\hemaravishankar.t\Documents\claims_intake` and will convert that into json format and validate all the fields, validate policy details against policyDetails table and validate provider details against providerDetails table and validate patient details against patientDetails table and finally generate a report in json format with all the valid and invalid fields."

## Overview

This feature extends claim intake (feature 001). After a claim file is converted to JSON and its own fields are checked, a new **Validation Agent** compares the claim's patient, provider and policy details with the reference tables **patientDetails**, **providerDetails** and **policyDetails**, then produces a JSON **Validation Report** listing every checked field as valid or invalid.

The flow for one run is:

1. The Intake Agent (feature 001) reads each `.md` claim file, converts it to a JSON claim record and checks the format of every field.
2. The Validation Agent checks the patient, provider and policy details of each claim against the reference tables.
3. The Report is printed as a summary on the console and saved in full as one JSON file.

## Clarifications

### Session 2026-12-14

- Q: Where do the policyDetails, providerDetails and patientDetails tables live? → A: In one local SQLite database file with three tables named `policyDetails`, `providerDetails` and `patientDetails`.
- Q: Where does the JSON report go? → A: A short summary is printed to the console and the full report is saved as one JSON file for the whole run.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Validate claim details against reference tables (Priority: P1)

A claims processor runs the agent on the claims folder. For each claim, the agent looks up the patient, the provider and the policy in the reference tables and compares the details written on the claim with the stored details.

**Why this priority**: Checking a claim against trusted records is what separates a well-formatted claim from a claim that can be trusted. Adjudication cannot rely on claim details that do not match the records.

**Independent Test**: Seed the reference tables with a few synthetic records, run the Validation Agent on prepared claim records (no claim files, no AI model) and check each field's result.

**Acceptance Scenarios**:

1. **Given** a claim whose patient, provider and policy details all match the reference tables, **When** the Validation Agent runs, **Then** every checked field is reported as valid and the claim is reported as valid.
2. **Given** a claim whose `patient.patient_id` is not in `patientDetails`, **When** the agent runs, **Then** the patient section is reported as invalid with the reason "patient not found" and the individual patient fields are not compared.
3. **Given** a claim whose patient is found but `patient.date_of_birth` differs from the stored value, **When** the agent runs, **Then** that field is reported as invalid and shows both the claim value and the stored value, and the other matching fields are reported as valid.
4. **Given** a claim whose `provider.provider_id` is not in `providerDetails`, **When** the agent runs, **Then** the provider section is reported as invalid with the reason "provider not found".
5. **Given** a claim whose policy number is found but the policy belongs to a different patient, **When** the agent runs, **Then** the policy section is reported as invalid with a reason naming the mismatch.
6. **Given** a claim whose service date is outside the policy's coverage dates, **When** the agent runs, **Then** the policy is reported as invalid with the reason "service date outside coverage period".
7. **Given** a claim field that is empty (not on the claim), **When** the agent runs, **Then** that field is reported as "not provided" and is neither valid nor invalid.

---

### User Story 2 - Generate the JSON validation report (Priority: P1)

After all claims are checked, the agent builds one JSON report that lists, for every claim, all the valid fields and all the invalid fields from both the field-format checks (feature 001) and the reference-table checks. A short summary is printed on the console and the full report is saved to a file.

**Why this priority**: The report is the deliverable of this feature. Without it the check results cannot be reviewed or handed to adjudication.

**Independent Test**: Give the report builder prepared validation results (no database, no AI model) and check the report's structure, counts and the saved file.

**Acceptance Scenarios**:

1. **Given** validation results for three claims, **When** the report is generated, **Then** one JSON file is saved containing one entry per claim and run totals (claims checked, valid claims, invalid claims, valid fields, invalid fields).
2. **Given** a claim with two invalid fields, **When** the report is generated, **Then** the claim's entry lists each invalid field with its path, the reason, the claim value and (for reference checks) the stored value, and lists the valid fields separately.
3. **Given** the run completes, **When** the console output is read, **Then** it shows the summary counts, the list of invalid claims with their invalid field paths and the path of the saved report file.
4. **Given** a claim file that could not be read or converted, **When** the report is generated, **Then** the claim appears in the report as invalid with the reason, and the other claims are still reported.

---

### User Story 3 - Run end to end from one command (Priority: P2)

The user runs one command on the claims folder and gets the console summary and the saved report, with no manual step between reading the files, validating and reporting.

**Why this priority**: It ties the parts together, but each part can be used and tested without it.

**Independent Test**: Run the command on a temporary folder of synthetic claim files and a temporary reference database, with the AI extraction stubbed, and check the exit code, console output and report file.

**Acceptance Scenarios**:

1. **Given** the claims folder and a reference database, **When** the user runs the command with no arguments, **Then** the folder is read, every claim is validated and the report is printed and saved.
2. **Given** the reference database file is missing or lacks one of the three tables, **When** the user runs the command, **Then** it stops with a clear error naming the database file or the missing table and exits with a non-zero code, and no report is written.
3. **Given** an empty claims folder, **When** the user runs the command, **Then** it finishes without error and the report shows 0 claims.

---

### Edge Cases

- **Claim folder missing or unreadable**: the run stops with a clear error naming the folder (same as feature 001).
- **Reference database missing, unreadable, or a table missing**: the run stops with a clear error; claims are not reported as invalid because of a setup problem.
- **Identifier missing on the claim** (no `patient_id`, `provider_id` or `policy_number`): that section is reported as invalid with the reason "identifier missing"; no lookup is made.
- **Provider identified only by `npi_or_reg_id`** (no `provider_id`): the provider is looked up by `npi_or_reg_id`.
- **Duplicate rows for one identifier in a reference table**: the section is reported as invalid with the reason "duplicate reference records".
- **Text differences that are only case, spacing or punctuation spacing** (for example `ananya  rao` and `Ananya Rao`): treated as matching.
- **Claims that already failed intake field checks** (feature 001): still checked against the reference tables, and both sets of results appear in the report.
- **Claim file converted by the AI model with a wrong value**: the reference check reports the mismatch; the agent does not correct values.
- **Reference tables contain sensitive-looking data**: only synthetic data is used in the repository; real data in a local database must not be copied into the repo, logs or tests.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The agent MUST read every `.md` file (not subfolders) from the claims folder `C:\Users\hemaravishankar.t\Documents\claims_intake`, which is the default when no folder argument is given. The user MAY pass a different folder on the command line, which takes priority. The folder is configured in the local `.env`, not hard-coded in committed code.
- **FR-002**: The agent MUST convert each claim file into one JSON claim record and check the format of every field, using the intake behavior and the nested claim schema of feature 001 (`specs/001-claim-intake/spec.md`, FR-002 and FR-012). This feature MUST reuse that behavior and MUST NOT duplicate it.
- **FR-003**: The agent MUST validate the patient details of each claim against the `patientDetails` table. The patient is found by `patient.patient_id`. Once found, `patient.name`, `patient.date_of_birth` and `patient.gender` are each compared with the stored values.
- **FR-004**: The agent MUST validate the provider details of each claim against the `providerDetails` table. The provider is found by `provider.provider_id`, or by `provider.npi_or_reg_id` when no `provider_id` is present. Once found, `provider.name`, `provider.npi_or_reg_id`, `provider.specialty`, `provider.in_network` and the address fields (`street`, `city`, `state`, `postal_code`, `country`) are each compared with the stored values.
- **FR-005**: The agent MUST validate the policy details of each claim against the `policyDetails` table. The policy is found by `patient.policy.policy_number`. Once found, `plan_name`, `insurer_name`, `settlement_mode`, `deductible_remaining` and `copay_percentage` are each compared with the stored values. The agent MUST also check that the policy belongs to the claim's patient and that `service_date_start` falls within the policy's coverage dates.
- **FR-006**: Every field comparison MUST produce one of four results: `valid` (claim and stored values match), `invalid` (they differ), `not_provided` (the claim has no value, so nothing to compare) or `not_checked` (the section could not be looked up, so its fields were not compared). A section whose record is not found, whose identifier is missing, or which has duplicate reference records MUST be reported as invalid with a reason.
- **FR-007**: Text comparisons MUST ignore case and extra spaces. Numbers MUST be compared by value (within 0.01 for amounts). Dates MUST be compared as dates. Booleans MUST be compared as booleans.
- **FR-008**: Each invalid field MUST report its full field path, a reason, the claim value and, for reference checks, the stored value. All problems in a claim MUST be reported together, not only the first.
- **FR-009**: The agent MUST generate one Validation Report in JSON for the run. The report MUST contain run totals and, for each claim, its source file, `claim_id`, an overall status (`valid` or `invalid`), the list of valid fields, the list of invalid fields, and the three reference sections (patient, provider, policy) with their lookup identifier, lookup result and field results, plus the field-format problems from feature 001. A claim is valid only when it has no invalid fields from either kind of check.
- **FR-010**: The agent MUST save the report as one JSON file per run in a reports folder, with the run date and time in the file name so that earlier reports are not overwritten, and MUST print a summary to the console (totals, the invalid claims with their invalid field paths, and the saved file path). The reports folder is configurable and defaults to a `reports` folder in the project.
- **FR-011**: The reference tables MUST be read-only for this feature. The agent MUST NOT insert, update or delete reference records.
- **FR-012**: The location of the reference database MUST be configurable in the local `.env`, with a project default for demos. If the database file or any of the three tables is missing, the agent MUST stop with a clear error and a non-zero exit code before reporting any claim.
- **FR-013**: A problem with one claim file MUST NOT stop the other files from being processed or reported.
- **FR-014**: The agent MUST NOT write claim or member details to log files. The saved report file is the intended output and may contain claim and reference values.
- **FR-015**: The agent MUST be usable and testable in parts: the Validation Agent and the report builder MUST each run without the AI model and without the claim files, given prepared inputs. Everything MUST run from one command that takes an optional folder path.
- **FR-016**: Each part (reference lookup and comparison, report building, end-to-end run) MUST have basic automated tests covering the main success path and at least one failure case, with no live AI model calls and no dependence on a real reference database.

### Key Entities

- **Claim Record**: the nested JSON claim from feature 001 (`intake`, claim fields, `patient` with `policy`, `provider` with `address`, `diagnoses`, `line_items`, `totals`).
- **patientDetails (reference table)**: one row per known patient. Assumed columns: `patient_id`, `name`, `date_of_birth`, `gender`.
- **providerDetails (reference table)**: one row per known provider. Assumed columns: `provider_id`, `name`, `npi_or_reg_id`, `specialty`, `in_network`, `street`, `city`, `state`, `postal_code`, `country`.
- **policyDetails (reference table)**: one row per known policy. Assumed columns: `policy_number`, `patient_id`, `plan_name`, `insurer_name`, `settlement_mode`, `deductible_remaining`, `copay_percentage`, `coverage_start`, `coverage_end`.
- **Field Result**: the outcome of one field check: `field` (full path), `status` (`valid`, `invalid`, `not_provided`, `not_checked`), `reason` (for invalid), `claim_value`, `reference_value`.
- **Section Result**: the outcome for patient, provider or policy: `lookup_key`, `lookup_value`, `record_found` (true or false), `status` (`valid` or `invalid`), `reason`, and the list of Field Results.
- **Claim Report Entry**: one claim in the report: `source_file`, `claim_id`, `status`, `intake` (the feature 001 result), the three Section Results, `valid_fields`, `invalid_fields`.
- **Validation Report**: the JSON for the run: `generated_at`, `claims_folder`, `reference_database`, `totals` (claims checked, valid claims, invalid claims, valid fields, invalid fields) and the list of Claim Report Entries.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a test set of synthetic claims where each reference field is made to match and then to differ, 100% of matches are reported valid and 100% of differences are reported invalid with both values shown.
- **SC-002**: 100% of claims whose patient, provider or policy is absent from the reference tables are reported invalid with a reason naming the missing record, and no field of that section is reported valid.
- **SC-003**: Every invalid claim in the report lists the full path and reason of each of its invalid fields, so a reviewer can fix a claim from the report alone.
- **SC-004**: A user can go from the claims folder to the saved report with one command and no manual step.
- **SC-005**: A folder of 10 claim files with a database of up to 1,000 rows per table is validated and reported in under 1 minute.
- **SC-006**: All automated tests for this feature pass without network access and without a real reference database.
- **SC-007**: Running the command twice never overwrites an earlier report file.

## Assumptions

- The reference tables are in one local SQLite database file. The default database file location and the reports folder are set in the local `.env`, with project defaults used for demos and tests.
- The column names listed under Key Entities are assumed because the table layouts were not supplied. If the real tables use other names, they are mapped in one place and the spec is updated. The coverage dates (`coverage_start`, `coverage_end`) and the `patient_id` on `policyDetails` are assumed to exist; if they do not, the coverage and ownership checks in FR-005 are dropped.
- This feature builds on feature 001 and uses its nested claim schema and field-format rules. Feature 001's own output (printing every claim as JSON) is unchanged.
- The claims folder for this feature is `claims_intake` (plural) under Documents, as written in this request. Feature 001 names `claim_intake` (singular). The folder in use is whatever the `.env` or the command line gives; the two specs are not required to share a folder.
- All claim files and reference data in the repository and tests are synthetic. No real member data or PHI is committed.
- The reference tables are populated outside this feature. A small script or fixture seeds a synthetic demo database for tests and demos only.
- The run is a command line program with no web interface (per the constitution). The model name and Groq API key come from `.env`, as in feature 001.
- Matching is exact apart from case, spacing and numeric tolerance (FR-007); no fuzzy or similarity matching.
- Adjudication and payment are out of scope; this feature only validates and reports.
- "Today" for date checks is the date the program runs.
- Compliance wording in any generated output is not an attestation of record.
