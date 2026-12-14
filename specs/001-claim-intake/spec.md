# Feature Specification: Claim Intake Agents

**Feature Branch**: `001-claim-intake`

**Created**: 2026-12-10

**Status**: Revised 2026-12-14 (nested claim schema clarified; implementation pending)

**Input**: User description: "Create two agents out of this: first agent will read the md files from a folder 'documents/claims_intake' and will convert that md file into json format and pass on to second agent and second agent will print that response in the console. Don't divide the md file into multiple md files." (revision of the original "claim intake agent" request)

**Revision 2026-12-14**: "Create an agent which will read the md files from folder and will convert that into json format and validate all the fields and print in the console." Every claim field now gets a value check, not only the required ones (FR-012).

**Revision 2026-12-14 (input folder)**: "Create an agent which will read the md files from folder "C:\Users\prakash.patil\Documents\claims_intake" and will convert that into json format and validate all the fields and print in the console." The claims folder is now named explicitly (FR-001).

## Overview

Claim intake is the first step of the claims pipeline. It is split into two agents:

- **Intake Agent** reads every claim document (Markdown `.md` file) in an input folder, converts each one into a structured JSON claim record and hands the results to the next agent.
- **Output Agent** receives the Intake Agent's response and prints it to the console so the user can see each claim as JSON.

The Output Agent is a stand-in for the later Claim Adjudication step: the hand-off between the two agents is the same hand-off adjudication will use later.

## Clarifications

### Session 2026-12-14

- Q: Should the Intake Agent output the new nested claim schema, and what happens to adjudication and payment fields a claim file cannot supply? → A: Intake outputs the full nested schema; claim `status`, every line's `adjudication` block and the `totals` amounts other than `total_billed` are `null`, to be filled later by the Claim Adjudication and Claim Payment agents.
- Q: Where do the source file name, the intake result (valid or invalid) and the list of problems go? → A: In a top-level `intake` object on each claim: `{"source_file", "status": "valid" | "invalid", "problems": [...]}`, kept separate from the claim's own `status`.
- Q: Which regions' claims should intake accept, given the INR example and an Indian provider registration ID? → A: Any region. `currency` is any three-letter ISO 4217 code; `npi_or_reg_id` is free text (letters, digits, hyphens), and only an all-digit value must be a 10-digit NPI; `service_code_system` is `CPT`, `HCPCS` or `OTHER`, and `OTHER` codes are not format-checked.
- Q: Which fields must a claim have for intake to mark it valid? → A: `claim_id`, `service_date_start`, `currency`, `patient.patient_id`, `provider.npi_or_reg_id`, at least one line item with `service_code` and `total_charge`, and `totals.total_billed`. All other fields are optional and checked only when present.
- Q: Should intake check that the money adds up? → A: Yes. When the numbers are present, each line's `total_charge` must equal `quantity` × `unit_charge`, and `totals.total_billed` must equal the sum of line `total_charge` values, within 0.01; a mismatch is a problem and makes the claim invalid.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Convert claim documents to JSON (Priority: P1)

A claims processor puts one or more claim documents written in Markdown into a folder and runs claim intake on that folder. The Intake Agent reads each file and turns it into a JSON claim record with the standard claim fields.

**Why this priority**: Turning free-form claim documents into structured records is the core value of intake. Nothing downstream (adjudication, payment) can work without it.

**Independent Test**: Run the Intake Agent alone on a folder with sample claim files and check that it returns one JSON record per file with the expected field values.

**Acceptance Scenarios**:

1. **Given** a folder with one complete claim `.md` file, **When** the Intake Agent runs on the folder, **Then** it returns one JSON claim record whose fields match the values in the file.
2. **Given** a folder with three claim `.md` files, **When** the Intake Agent runs, **Then** it returns three JSON claim records, one per file, each tagged with its source file name.
3. **Given** a claim file that is missing a required field (for example the patient ID), **When** the Intake Agent runs, **Then** the record is still returned, is marked as invalid and lists which required fields are missing.
4. **Given** a claim file where every required field is present but an optional field has a bad value (for example a diagnosis code `12345` or a patient date of birth after the service start date), **When** the Intake Agent runs, **Then** the record is marked invalid and the problem names that field and the reason.
5. **Given** a claim file with several bad fields, **When** the Intake Agent runs, **Then** every problem is listed, not just the first one found.

---

### User Story 2 - Hand off and print the results (Priority: P2)

After intake finishes, the Intake Agent passes its response to the Output Agent, which prints every claim record as readable JSON along with a short summary (files read, valid claims, invalid claims).

**Why this priority**: It lets the user see the outcome and proves the agent-to-agent hand-off works, but it depends on Story 1 producing records.

**Independent Test**: Give the Output Agent a prepared intake response (without running the Intake Agent) and check the printed output contains each record and the correct summary counts.

**Acceptance Scenarios**:

1. **Given** an intake response with two valid claims, **When** the Output Agent receives it, **Then** it prints both claims as formatted JSON and a summary of "2 files, 2 valid, 0 invalid".
2. **Given** an intake response with one valid and one invalid claim, **When** the Output Agent receives it, **Then** it prints both, and the invalid claim shows its list of problems.
3. **Given** the user runs claim intake from the command line on a folder, **When** the run completes, **Then** the Intake Agent's response is passed to the Output Agent and printed without any manual step in between.

---

### Edge Cases

- **Empty folder**: no `.md` files found. The run finishes without error and the Output Agent prints a summary of "0 files".
- **Folder does not exist or cannot be read**: the run stops with a clear error message naming the folder.
- **Non-Markdown files in the folder** (for example `.txt`, `.pdf`): ignored, not counted.
- **Empty or unreadable `.md` file**: returned as an invalid record with a reason, and other files are still processed.
- **Invalid values** (for example a billed amount that is not a number, or a date that is not a real date): the record is marked invalid with the field and reason.
- **Optional field left out** (for example no patient name or no diagnoses): not a problem. Only a value that is present and wrong makes the record invalid.
- **Dates in the future**, a date of birth after the service start date, or a service end or submitted date before the service start date: the record is marked invalid.
- **Total billed or line total charge of zero**: the record is marked invalid (a claim must bill something).
- **Amounts that do not add up** (a line total that is not quantity × unit charge, or a total billed that is not the sum of line totals, by more than 0.01): the record is marked invalid with the field and both amounts.
- **Conversion service unavailable** (if the Intake Agent uses an AI model to extract fields): that file is marked invalid with the reason, and the rest of the folder is still processed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The Intake Agent MUST read every file with the `.md` extension (not subfolders) from the claims folder `C:\Users\prakash.patil\Documents\claims_intake`, which is the default when the program is run with no folder argument. The user MAY pass a different folder path, absolute or relative, on the command line, which takes priority. The folder is configured on the user's machine (the local `.env` file), not hard-coded in committed code; on a machine where it is not configured, the default is `documents/claims_intake` in the project.
- **FR-002**: The Intake Agent MUST convert each `.md` file, read as a whole, into one JSON claim record containing the claim fields listed under Key Entities. A claim file MUST NOT be divided into multiple `.md` files or into multiple records, and the system MUST NOT create, split or modify any `.md` file in the input folder.
- **FR-003**: Each claim record MUST include the name of the source file it came from, in `intake.source_file`.
- **FR-004**: The Intake Agent MUST check each record for required fields and valid values, and MUST mark each record as valid or invalid with a list of problems, in `intake.status` and `intake.problems`.
- **FR-005**: A problem with one file MUST NOT stop the other files from being processed.
- **FR-006**: The Intake Agent MUST return a single intake response containing all claim records and summary counts (files read, valid, invalid).
- **FR-007**: The Intake Agent MUST pass its response directly to the Output Agent.
- **FR-008**: The Output Agent MUST print each claim record to the console (standard output) as indented, human-readable JSON, followed by the summary counts.
- **FR-009**: The two agents MUST be runnable together from a single command that takes the folder path, and each agent MUST also be usable and testable on its own.
- **FR-010**: The system MUST NOT write member details from claim files to log files; printing claim records to the screen is the intended output.
- **FR-011**: Each agent MUST have basic automated tests covering its main success path and at least one failure case, with no live AI model calls in tests.
- **FR-012**: The Intake Agent MUST check the value of every claim field that is present, required or not, using the rules in the Field Validation Rules table. Each problem MUST name the field and the reason, and all problems in a record MUST be reported together. Field checks MUST be plain code, not left to the AI model.

### Field Validation Rules

| Field | Required | Rule when a value is present |
|-------|----------|------------------------------|
| `claim_id` | Yes | Letters, digits and hyphens only; 30 characters or fewer |
| `claim_type`, `settlement_mode`, `patient.gender`, `provider.specialty` | No | Text as written |
| `submitted_date` | No | A real date, not in the future, not before `service_date_start` |
| `service_date_start` | Yes | A real date, not in the future |
| `service_date_end` | No | A real date, not in the future, not before `service_date_start` |
| `currency` | Yes | A three-letter ISO 4217 code in upper case (for example `INR`, `USD`) |
| `patient.patient_id`, `provider.provider_id`, `patient.policy.policy_number` | `patient_id` only | Letters, digits and hyphens only; 30 characters or fewer |
| `patient.name` | No | Contains at least one letter; only letters, spaces, hyphens, apostrophes and periods |
| `patient.date_of_birth` | No | A real date, not in the future, not after `service_date_start` |
| `provider.name`, `patient.policy.plan_name`, `patient.policy.insurer_name` | No | Contains at least one letter |
| `provider.npi_or_reg_id` | Yes | Letters, digits and hyphens, 30 characters or fewer; if all digits, exactly 10 digits (an NPI) |
| `provider.in_network` | No | `true` or `false` |
| `provider.address.*` | No | Text as written; `country` is a two-letter ISO 3166 code in upper case |
| `patient.policy.deductible_remaining` | No | A number zero or greater |
| `patient.policy.copay_percentage` | No | A number from 0 to 100 |
| `diagnoses[].code` | No | `code_system` is `ICD-10`; code in ICD-10 format: a letter, a digit, a letter or digit, then optionally a period and 1 to 4 letters or digits (for example `J20.9`) |
| `line_items` | Yes (at least one) | Each line has `service_code` and `total_charge` |
| `line_items[].service_code` | Yes | `service_code_system` is `CPT`, `HCPCS` or `OTHER`. A `CPT` code is 5 digits, or 4 digits and a letter; a `HCPCS` code is a letter and 4 digits (for example `J1100`); an `OTHER` code is not format-checked |
| `line_items[].quantity` | No | A whole number greater than zero |
| `line_items[].unit_charge` | No | A number zero or greater |
| `line_items[].total_charge` | Yes | A number greater than zero; when `quantity` and `unit_charge` are present, equals `quantity` × `unit_charge` within 0.01 |
| `line_items[].diagnosis_pointers` | No | Each value matches a `diagnoses[].sequence` |
| `totals.total_billed` | Yes | A number greater than zero; equals the sum of `line_items[].total_charge` within 0.01 |

Each problem names the full field path, for example `line_items[2].service_code: 9921 is not a valid CPT code`. Adjudication and payment fields (`status`, `line_items[].adjudication`, and `totals` other than `total_billed`) are not checked by intake.

Placeholder text such as "N/A", "unknown" or "-" counts as not present.

### Key Entities

- **Claim Document**: a Markdown file describing one health insurance claim in plain text, sections or a table.
- **Claim Record**: the JSON form of one claim, in the nested claim schema supplied on 2026-12-14:
  - `intake`: `source_file`, `status` (`valid` or `invalid`), `problems` (list). This is the intake result and is separate from the claim's own `status`.
  - Claim: `claim_id`, `claim_type`, `status`, `submitted_date`, `service_date_start`, `service_date_end`, `currency`.
  - `patient`: `patient_id`, `name`, `date_of_birth`, `gender`, and `policy` (`policy_number`, `plan_name`, `insurer_name`, `settlement_mode`, `deductible_remaining`, `copay_percentage`).
  - `provider`: `provider_id`, `name`, `npi_or_reg_id`, `specialty`, `in_network`, and `address` (`street`, `city`, `state`, `postal_code`, `country`).
  - `diagnoses` (list): `sequence`, `code_system`, `code`, `description`.
  - `line_items` (list): `line_number`, `service_code_system`, `service_code`, `description`, `quantity`, `unit_charge`, `total_charge`, `diagnosis_pointers`, `adjudication` (`allowed_amount`, `deductible_applied`, `copay_applied`, `plan_paid`, `patient_responsibility`, `adjustment_reason_codes`).
  - `totals`: `total_billed`, `total_allowed`, `total_plan_paid`, `total_patient_responsibility`.
  - Intake owns everything except claim `status`, each line's `adjudication` and the `totals` amounts other than `total_billed`; intake sets those to `null` for Claim Adjudication and Claim Payment to fill. Any field not found in the claim file is `null` (lists are empty).
- **Intake Response**: what the Intake Agent hands to the Output Agent. Contains the list of claim records and summary counts (files read, valid, invalid).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For a set of 10 well-formed sample claim files, 100% are converted with every required field matching the source file.
- **SC-002**: Every claim file with a missing required field, or with any field value that breaks a rule in the Field Validation Rules table, is flagged as invalid and the problem names the specific field.
- **SC-006**: For a test set covering each rule in the Field Validation Rules table, 100% of rule breaks are reported and no well-formed field is reported as a problem.
- **SC-003**: A user can run intake on a folder and see the printed results with one command, with no manual steps between the two agents.
- **SC-004**: A folder of 10 claim files is processed and printed in under 1 minute.
- **SC-005**: All automated tests for both agents pass without network access.

## Assumptions

- Each `.md` file holds exactly one claim and is processed as one unit; files are never split.
- Claim files to process are placed in `C:\Users\prakash.patil\Documents\claims_intake`. The project's `documents/claims_intake` folder holds only synthetic sample claims used for demos and as the fallback default on other machines.
- Claim files may be in any reasonable Markdown layout (labeled lines, headings or a table); the Intake Agent is responsible for finding the fields regardless of layout.
- All claim files used in development and testing are synthetic. No real member data or PHI is used.
- The program runs from the command line; there is no web interface (per the constitution).
- Printing to the console is the only output for this feature. Saving JSON to files and passing records to Claim Adjudication are later features.
- Dates are normalized to `YYYY-MM-DD`. Amounts are numbers in the claim's `currency`; claims from any region are accepted.
- "Today" for future-date checks is the date the program runs.
- Code checks are format checks only. Whether a diagnosis or procedure code actually exists, or is covered, is a Claim Adjudication concern.
- Upper- and lower-case codes are both accepted and are stored in upper case.
