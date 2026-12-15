---

description: "Task list for the Claim Reference Validation and Report feature"
---

# Tasks: Claim Reference Validation and Report

**Input**: Design documents from `/specs/002-claim-reference-validation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/agents.md, contracts/cli.md, quickstart.md. Feature 001 code in `src/claims/` is reused unchanged.

**Tests**: Required. Spec FR-016 and Constitution Principle IV: every part gets a success test and at least one failure test, with no live LLM call, an in-memory SQLite database and report files in `tmp_path`.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 (validate against reference tables), US2 (JSON report), US3 (one-command run)
- Paths are relative to the repository root. Commands use `uv run`.

## Decisions used by these tasks (open items in checklists/reference-and-report.md)

- Scope of "validated against tables" is the three tables in the spec: patient, provider and policy fields listed in data-model.md "Field mapping". Diagnoses, line items and top-level claim fields keep their feature 001 format checks only (checklist CHK001 to CHK003; revisit with `/speckit-clarify` if wider scope is wanted).
- Column names are the assumed layout in data-model.md (CHK008). All column knowledge lives in `src/claims/reference_db.py`.
- `not_provided` and `not_checked` fields appear in the section's `fields` list but not in `valid_fields` or `invalid_fields` and are not counted in the totals (CHK018, CHK019).
- The claims folder is whatever `input-folder` in `.env` or the command line gives (CHK030).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Ignore rules and folders. No new dependency is needed (`sqlite3` is in the standard library).

- [X] T001 Update `.gitignore` at the repository root: add `data/*.db`, `reports/` and keep `.env` ignored (create the file if it does not exist; do not remove existing entries)
- [X] T002 [P] Create `data/.gitkeep` so the `data/` folder exists in git while `reference.db` stays ignored

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Models, configuration, database access, seed data and comparison rules that every story depends on.

**CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 [P] Create Pydantic models in `src/claims/validation_models.py` exactly as in data-model.md: `FieldResult`, `SectionResult`, `ClaimValidation`, `ValidationResponse`, `ReportField`, `ClaimReportEntry`, `ValidationReport` (with the nested `totals` object). Constrained fields to implement: `FieldResult.status`, `SectionResult.section`, `SectionResult.status`, `ClaimReportEntry.status` (Literal types per `data-model.md`); `SectionResult.fields` and `ClaimReportEntry.valid_fields` / `invalid_fields` default to empty lists. Reuse `IntakeInfo` from `src/claims/models.py`. Module docstring; type hints
- [X] T004 [P] Write tests in `tests/test_config.py` (append to the existing file) for `load_reference_db` and `load_reports_folder`: values read from a temp `.env` (`reference-db`, `reports-folder`); environment variables `CLAIMS_REFERENCE_DB` and `CLAIMS_REPORTS_FOLDER` used when the file has no value; defaults `data/reference.db` and `reports` resolved against `PROJECT_ROOT` when nothing is set
- [X] T005 Implement `load_reference_db(env_path: Path | None = None) -> Path` and `load_reports_folder(env_path: Path | None = None) -> Path` in `src/claims/config.py` using the existing `_read_env` helper, so T004 passes (research.md section 3). Relative paths resolve against `PROJECT_ROOT`
- [X] T006 [P] Write tests in `tests/test_seed_reference.py`: `create_schema` on an in-memory connection creates the three tables with the columns in data-model.md; `seed_demo_data` inserts rows (counts greater than zero in each table); `main` on a new temp file path returns 0 and creates the file; `main` on an existing file without `--force` returns 1 and leaves it unchanged; with `--force` returns 0
- [X] T007 Implement `src/claims/seed_reference.py` per contracts/agents.md so T006 passes: `create_schema(conn)` with the DDL for `patientDetails` (`patient_id` PRIMARY KEY), `providerDetails` (`provider_id` PRIMARY KEY, index on `npi_or_reg_id`) and `policyDetails` (`policy_number` PRIMARY KEY) with the columns and types in data-model.md; `seed_demo_data(conn)` inserts synthetic rows only: at least 3 patients, 3 providers (one with `in_network` 0), 3 policies (one with a `coverage_end` before late 2026, one owned by a different patient than a sample claim would name), matching the sample claim IDs used in feature 001 samples (for example `PAT-10492`, `PRV-5555`, `POL-IND-000001`) and a few deliberate differences; `main(argv)` with optional `path` (default from `load_reference_db()`) and `--force`; creates the parent folder if needed. Add `if __name__ == "__main__": raise SystemExit(main())`
- [X] T008 [P] Write tests in `tests/test_compare.py`: `same_text` ignores case and extra spaces (`"ananya  rao"` equals `"Ananya Rao"`) and is false for `"Ananya Rao"` versus `"Ananya Roa"`; `same_number` true within 0.01 (`1500.00` and `1500.009`) and false at 0.02; `same_date` true for `"2026-11-15"` and `"2026-11-15"`, false for different dates and false (not an exception) for an unreadable stored date; `same_bool` maps stored `1` to `True` and `0` to `False`; every function returns false when exactly one side is `None` and the caller decides the status (research.md section 7)
- [X] T009 Implement `src/claims/compare.py` with `same_text`, `same_number`, `same_date`, `same_bool` per contracts/agents.md and research.md section 6, so T008 passes. Pure functions, no I/O, no LangChain import. Add a small helper `is_valid_date(value: str | None) -> bool` used to report `reference value is not a valid date`
- [X] T010 [P] Write tests in `tests/test_reference_db.py` with an in-memory connection seeded through `create_schema` and `seed_demo_data`: `check_schema` passes on a seeded database; raises `ReferenceDbError` naming the table when `policyDetails` is dropped and naming the column when one column is missing; `find_patient` returns one row for a known ID and an empty list for an unknown ID; `find_provider` finds by `provider_id` and, when `provider_id` is `None`, by `npi_or_reg_id`; a duplicated `npi_or_reg_id` returns two rows; `find_policy` returns one row; a lookup value such as `"x' OR '1'='1"` returns an empty list (parameterized SQL); `connect` on a missing file path raises `ReferenceDbError("reference database not found: <path>")`; a file database opened with `connect(path)` rejects an `INSERT` with `sqlite3.OperationalError` (read-only)
- [X] T011 Implement `src/claims/reference_db.py` per contracts/agents.md and research.md sections 1 to 5: `ReferenceDbError`, `connect` (`":memory:"` or `file:<path>?mode=ro` URI with `uri=True`, `row_factory = sqlite3.Row`), the `COLUMNS` mapping (table to expected columns, from data-model.md) and `check_schema`, plus `find_patient`, `find_provider`, `find_policy` with parameterized queries and double-quoted table names. Make T010 pass. Standard library only

**Checkpoint**: `uv run pytest tests/test_config.py tests/test_seed_reference.py tests/test_compare.py tests/test_reference_db.py` passes

---

## Phase 3: User Story 1 - Validate claim details against reference tables (Priority: P1) MVP

**Goal**: The Validation Agent compares each claim's patient, provider and policy details with the tables and returns a `ValidationResponse` with one `SectionResult` per section per claim.

**Independent Test**: Seed an in-memory database, build `ClaimRecord` objects by hand (using the factories in `tests/factories.py`), call `run_validation(response, conn)` and check every `FieldResult`. No LLM, no files.

### Tests for User Story 1

- [X] T012 [US1] Write tests in `tests/test_validation_agent.py` using an in-memory seeded database and claim records built from `tests/factories.py` (extend the factory only if a needed field is missing). Cover each spec acceptance scenario with exact reason text from data-model.md "Rules": (a) a fully matching claim gives all three sections `valid` and every compared field `valid`; (b) unknown `patient_id` gives `patient not found`, section `invalid`, its fields `not_checked`; (c) `patient.date_of_birth` differing by one day gives that field `invalid` with `claim_value` and `reference_value` and the other patient fields `valid`; (d) unknown `provider_id` gives `provider not found`; (e) provider with no `provider_id` is found by `npi_or_reg_id`; (f) a policy owned by a different patient gives `policy belongs to a different patient` and the other policy fields are still compared; (g) `service_date_start` after `coverage_end` gives `service date outside coverage period` (and a `NULL` `coverage_end` is open-ended); (h) an empty claim field gives `not_provided`; (i) missing `patient_id`, `provider_id` and `npi_or_reg_id`, or `policy_number` gives `identifier missing` for that section; (j) duplicate provider rows give `duplicate reference records`; (k) a stored `NULL` where the claim has a value gives `no value on file`; (l) an `invalid_record` claim (feature 001) gives three `identifier missing` sections; (m) a database missing a table makes `run_validation` raise `ReferenceDbError` before any claim is processed; (n) address and `in_network` comparisons (case and spacing ignored, `1` equals `True`); (o) `deductible_remaining` `1500.005` equals stored `1500.00`

### Implementation for User Story 1

- [X] T013 [US1] Implement `run_validation(response: IntakeResponse, conn: sqlite3.Connection) -> ValidationResponse` in `src/claims/agents/validation_agent.py` per contracts/agents.md so T012 passes. Structure: `check_schema(conn)` first; one private function per section (`_patient_section`, `_provider_section`, `_policy_section`), each returning a `SectionResult`; a small table-driven helper `_compare_fields` that takes (field path, claim value, stored value, compare function) rows built from the data-model.md "Field mapping" table. Constrained values to implement as written in `data-model.md`: `SectionResult.reason` texts, `FieldResult.status`, `FieldResult.reason` texts. A section failure adds `not_checked` results for its fields. Policy ownership and coverage checks add `FieldResult`s with field `policy.patient_id` and `policy.coverage`. No LLM import, no logging of claim values, no writes to the database. Module docstring

**Checkpoint**: `uv run pytest tests/test_validation_agent.py` passes; Story 1 works on its own from Python

---

## Phase 4: User Story 2 - Generate the JSON validation report (Priority: P1)

**Goal**: The Report Agent merges feature 001 format problems and the reference results into one `ValidationReport`, saves it as a JSON file and prints a console summary.

**Independent Test**: Build an `IntakeResponse` and a `ValidationResponse` by hand, call `run_report(...)` with `tmp_path`, a fixed clock and a collecting `write`, then check the report, the saved file and the printed text. No database, no LLM.

### Tests for User Story 2

- [X] T014 [US2] Write tests in `tests/test_report_agent.py` for `build_report`: (a) three claims give `totals.claims_checked == 3` with correct `valid_claims`, `invalid_claims`, `valid_fields`, `invalid_fields` counts; (b) a claim with two invalid reference fields lists both in `invalid_fields` with `source` equal to the table name, `reason`, `claim_value`, `reference_value`; (c) a feature 001 problem `diagnoses[1].code: 12345 is not a valid ICD-10 code` appears in `invalid_fields` with path `diagnoses[1].code`, `source` `format` and the reason text after the first `: `; (d) a present scalar field that passed format checks (for example `claim_id`) appears in `valid_fields` with `source` `format`; `intake`, `null` values, empty lists and adjudication fields do not appear; (e) a section failure adds an `invalid_fields` entry with field `patient` and reason `patient not found`; (f) `not_provided` and `not_checked` fields are in neither list nor in the totals; (g) overall `status` is `valid` only when there are no invalid fields and the intake status is `valid`; (h) an `invalid_record` claim (file could not be converted) appears with `status` `invalid` and its reason in `invalid_fields`; (i) every checked field appears in exactly one of the two lists
- [X] T015 [US2] Write tests in `tests/test_report_agent.py` for `save_report` and `run_report`: (a) the file `validation-report-20261214-101500.json` is created in a not-yet-existing reports folder with a fixed `now`; (b) the saved JSON parses and equals `report.model_dump(mode="json")` and keeps non-ASCII characters readable; (c) a second save in the same second creates `...-1.json` and leaves the first file unchanged (SC-007); (d) `run_report` prints the first summary line `Validated {n} claims: {valid} valid, {invalid} invalid (fields: {vf} valid, {if} invalid)`, the `Invalid claims:` block with one line per invalid claim in the form `<source_file>: <field> (<reason>), ...`, and the last line `Report saved: <path>`; (e) the `Invalid claims:` block is omitted when all claims are valid; (f) an empty response prints `Validated 0 claims: 0 valid, 0 invalid (fields: 0 valid, 0 invalid)` and still saves a report with an empty `claims` list; (g) `run_report` returns the same text it passed to `write`

### Implementation for User Story 2

- [X] T016 [US2] Implement `build_report(...)` in `src/claims/agents/report_agent.py` per contracts/agents.md and research.md section 8 so T014 passes: merge `IntakeResponse` and `ValidationResponse` by `source_file`; split each feature 001 problem string at the first `: `; walk the `ClaimRecord` (`model_dump(mode="json")`) to leaf scalar paths such as `line_items[1].service_code`, skipping `intake`, `None` values, empty lists and the adjudication and payment fields; compute `ClaimReportEntry.status` and the `ValidationReport.totals`. Constrained values per `data-model.md`: `ClaimReportEntry.status`, `ReportField.source`, `ValidationReport.totals`. `generated_at` from the injected `now` as ISO 8601
- [X] T017 [US2] Implement `save_report(...)` and `run_report(...)` in `src/claims/agents/report_agent.py` per contracts/cli.md "Console output" and "Report file" so T015 passes: create the folder with `parents=True, exist_ok=True`; name `validation-report-YYYYMMDD-HHMMSS.json` with a `-1`, `-2` suffix on a clash (open with exclusive create mode `"x"` so a file is never overwritten); write UTF-8, `indent=2`, `ensure_ascii=False`; `run_report` calls `write` once with the full summary text and returns `(report, path, text)`. Module docstring; never log claim values

**Checkpoint**: `uv run pytest tests/test_report_agent.py` passes; Story 2 works on its own from Python

---

## Phase 5: User Story 3 - Run end to end from one command (Priority: P2)

**Goal**: One command reads the folder, converts and checks the claims, validates them against the database and saves and prints the report.

**Independent Test**: Run `main([...])` with a fake extractor, an in-memory-seeded or temp-file database and a temp reports folder; check exit code, console output and the report file.

### Tests for User Story 3

- [X] T018 [P] [US3] Write tests in `tests/test_validation_graph.py`: build the graph with a fake extractor (reuse `tests/factories.py`), a seeded in-memory connection, `tmp_path` reports folder and a collecting `write`; invoke with `{"folder": <temp folder with fixture claim files from tests/fixtures>}`; assert final state holds `intake_response`, `validation_response`, `report`, `report_path` (file exists) and `printed` containing the summary line
- [X] T019 [P] [US3] Write tests in `tests/test_validate_cli.py` for `main(argv)` with `load_settings`, `build_extractor`, `load_input_folder`, `load_reference_db` and `load_reports_folder` patched via `monkeypatch` (so a developer's real `.env` never leaks into tests), and a seeded temp SQLite file as the database: (a) valid folder returns 0, stdout contains `Validated` and `Report saved:`, and a report file exists; (b) missing folder prints `Error: folder not found: <path>` to stderr and returns 1; (c) `ConfigError` prints `Error: missing 'groq-api-key' in .env` and returns 2; (d) missing database file prints `Error: reference database not found: <path>` and returns 3 with no report written; (e) a database without `patientDetails` prints `Error: reference database is missing table or column: patientDetails` and returns 3; (f) an empty folder returns 0 and writes a report with 0 claims; (g) running twice leaves two report files; (h) the command-line folder argument overrides the `.env` folder

### Implementation for User Story 3

- [X] T020 [US3] Implement `build_validation_graph(...)` in `src/claims/validation_graph.py` per contracts/agents.md: `ValidationState` TypedDict (`folder`, `intake_response`, `validation_response`, `report`, `report_path`, `printed`); nodes `intake` (`run_intake`), `validate` (`run_validation`), `report` (`run_report`); edges `START -> intake -> validate -> report -> END`; return the compiled graph. LangGraph is imported only in this module. Make T018 pass
- [X] T021 [US3] Implement `main(argv: list[str] | None = None) -> int` in `src/claims/validate_cli.py` per contracts/cli.md: `argparse` with optional positional `folder`; resolve the folder as the argument, else `load_input_folder()`, else `documents/claims_intake`; check the folder exists (exit 1); `load_settings()` (exit 2 on `ConfigError`); open the database with `connect(load_reference_db())` and `check_schema` (exit 3 on `ReferenceDbError`, before the graph runs); `build_extractor(settings.model, settings.api_key)`; `build_validation_graph(...).invoke({"folder": folder})`; close the connection; return 0. Add `if __name__ == "__main__": raise SystemExit(main())`. Make T019 pass. Do not touch `src/claims/cli.py`
- [X] T022 [US3] Run `uv run python -m claims.seed_reference` to create the demo database `data/reference.db`, then `uv run python -m claims.validate_cli` against a temporary folder of the synthetic sample claims; confirm the console output matches contracts/cli.md and a report file is saved. Skip the live Groq call if no valid `.env` is available and record that here; **Recorded: demo `data/reference.db` created; the live Groq run was skipped (it sends claim text to an external service, user has not confirmed the claim files are synthetic). Offline CLI flow is covered by tests/test_validate_cli.py.** the tests already cover the flow offline

**Checkpoint**: `uv run pytest` passes; the command runs end to end

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T023 [P] Update `README.md` with a short "Reference validation" section: `.env` keys `reference-db` and `reports-folder`, the seed command, the run command `python -m claims.validate_cli`, a note that the report file holds claim values (synthetic only here, git-ignored), and test and lint commands (from quickstart.md)
- [X] T024 [P] Make sure no module logs claim values: search `src/claims/reference_db.py`, `src/claims/compare.py`, `src/claims/agents/validation_agent.py`, `src/claims/agents/report_agent.py`, `src/claims/validation_graph.py` and `src/claims/validate_cli.py` for `logging`, `print(` and `logger` uses; only the report agent's console summary may print claim paths and reasons (FR-014)
- [X] T025 Run `uv run ruff format .` and `uv run ruff check .`; fix every reported issue in `src/` and `tests/`
- [X] T026 Run `uv run pytest` and confirm all tests (feature 001 and 002) pass without network access
- [ ] T027 Run the quickstart.md steps 4 and 5 by hand: normal run, empty folder (exit 0), missing folder (exit 1), wrong `reference-db` path (exit 3, no report), two runs give two report files; confirm no API key and no claim contents appear in logs. The live extraction step sends the claim text to Groq, so run it only after the user confirms the files in the claims folder are synthetic

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies
- **Foundational (Phase 2)**: depends on Setup; blocks all stories. Order inside it: T003 any time; T004 before T005; T006 before T007; T008 before T009; T007 before T010 and T011 (the tests use the schema and seed); T010 before T011
- **US1 (Phase 3)**: depends on T003, T009, T011 (and T007 for test data)
- **US2 (Phase 4)**: depends on T003 only for models; its tests use hand-built responses, so it can run alongside US1. T014 and T015 before T016 and T017; T016 before T017
- **US3 (Phase 5)**: depends on US1 and US2 (the graph calls both agents) and on T005 (config)
- **Polish (Phase 6)**: depends on all stories

### Within Each Story

- Tests are written first and fail before the implementation task
- T012 before T013; T014 and T015 before T016 and T017; T018 and T019 before T020 and T021

### Parallel Opportunities

- Setup: T001 and T002 together
- Foundational: T003, T004, T006, T008, T010 (different files); then T005, T007, T009, T011 in dependency order
- US1 and US2 can be built in parallel by different people (different files)
- US3: T018 and T019 together
- Polish: T023 and T024 together

---

## Parallel Example: Foundational tests

```bash
Task: "Write config tests in tests/test_config.py (T004)"
Task: "Write seed tests in tests/test_seed_reference.py (T006)"
Task: "Write comparison tests in tests/test_compare.py (T008)"
Task: "Write reference DB tests in tests/test_reference_db.py (T010)"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 Setup, then Phase 2 Foundational
2. Phase 3 (US1): the Validation Agent compares claim details with the tables
3. Stop and validate with `uv run pytest tests/test_validation_agent.py`

### Incremental Delivery

1. Setup + Foundational: config, models, database access, seed data and comparison rules tested
2. US1: table validation working and tested (MVP)
3. US2: JSON report saved and summarised
4. US3: LangGraph hand-off and one-command CLI
5. Polish: README, lint, full test run, manual quickstart check

---

## Notes

- [P] tasks touch different files and have no dependency on incomplete tasks
- All seed data, fixtures and sample claims are synthetic; never add real member data or PHI
- The reference tables are read-only to the application; only the seed script writes
- Never print or log the API key; claim values appear only in the saved report and the console summary
- Commit after each phase
