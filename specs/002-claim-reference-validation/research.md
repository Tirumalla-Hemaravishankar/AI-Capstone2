# Research: Claim Reference Validation and Report

All decisions below resolve open points for the plan. None blocks implementation.

## 1. Database access: standard library `sqlite3`

- **Decision**: Use `sqlite3` from the standard library. No ORM.
- **Rationale**: Three small tables and a handful of fixed lookups. Matches Simplicity First and needs no new dependency.
- **Alternatives**: SQLAlchemy (extra dependency and layers for no gain); loading tables into pandas (heavy, not needed).

## 2. In-memory versus persistent database

- **Decision**: One connection helper. `":memory:"` gives an in-memory database (tests, quick experiments). A file path gives the persistent database. File databases are opened read-only through the URI `file:<path>?mode=ro`, so the application cannot change reference data (FR-011). The seed script is the only code that opens a file for writing.
- **Rationale**: Same code path for both, and read-only mode enforces the "no writes" rule in the database instead of relying on discipline.
- **Alternatives**: Two separate code paths (more code to test).
- **Note**: An in-memory database is private to its connection, so tests seed and read through the same connection object.

## 3. Configuration

- **Decision**: `.env` keys `reference-db` (database file path) and `reports-folder` (report output folder), read through the existing `_read_env` helper, with environment variable fallbacks `CLAIMS_REFERENCE_DB` and `CLAIMS_REPORTS_FOLDER`. Defaults: `data/reference.db` and `reports`, resolved against the project root.
- **Rationale**: Same pattern as `input-folder` in feature 001; machine-specific paths stay out of committed code.

## 4. Table and column names

- **Decision**: Tables are named exactly `patientDetails`, `providerDetails` and `policyDetails` (mixed case, as in the request), quoted in SQL. Columns use snake_case (see data-model.md). A single `COLUMNS` mapping in `reference_db.py` maps columns to claim field paths, so a different real layout needs a change in one place.
- **Rationale**: The real column names were not supplied (spec Assumptions). One mapping keeps the assumption cheap to correct.
- **Check at startup**: confirm each table exists in `sqlite_master` and has the expected columns; a missing table or column stops the run before any claim is reported (FR-012).

## 5. Lookup keys and rules

- **Decision**: Patient by `patient_id`. Provider by `provider_id`, else by `npi_or_reg_id`. Policy by `policy_number`. If a lookup returns more than one row (possible when the key is not a primary key, such as `npi_or_reg_id`), the section is invalid with reason "duplicate reference records". Policy ownership compares `policyDetails.patient_id` with the claim's `patient_id`; coverage compares `service_date_start` with `coverage_start` and `coverage_end` (inclusive; a null `coverage_end` means open-ended).
- **Rationale**: Directly from spec FR-003 to FR-006.

## 6. Comparison rules

- **Decision**: In `compare.py`, four plain functions, each returning `True` or `False` for "same":
  - text: `casefold()` and collapse runs of whitespace; both sides stripped.
  - number: absolute difference of 0.01 or less.
  - date: compare `date` values (claim side is already `YYYY-MM-DD` from feature 001; stored side parsed with `date.fromisoformat`; a stored value that is not a valid date is reported invalid with reason "reference value is not a valid date").
  - boolean: stored `0/1` (SQLite has no boolean type) mapped to `False/True`.
- **Rationale**: Spec FR-007. No fuzzy matching (spec Assumptions).

## 7. Field result statuses

- **Decision**: `valid`, `invalid`, `not_provided` (claim value is `None`), `not_checked` (section not looked up). A stored value that is `NULL` while the claim has a value is `invalid` with reason "no value on file".
- **Rationale**: Spec FR-006. Keeps "nothing to compare" separate from "wrong".

## 8. Building `valid_fields` and `invalid_fields` for the report

- **Decision**: Each claim entry has two lists. `invalid_fields` holds every invalid reference field plus every feature 001 format problem (split at the first `: ` into path and reason; `source` is `format`). `valid_fields` holds every reference field that matched (`source` is the table name) plus every present scalar claim field that passed the format checks (`source` is `format`). Present scalar fields are found by walking the Claim Record and skipping `intake`, `null` values, empty lists and adjudication and payment fields; a field is a format pass when its path is not named in the claim's problems. Sections, lists and nested objects are walked to leaf scalars with full paths such as `line_items[1].service_code`.
- **Rationale**: Spec FR-009 asks for "all the valid and invalid fields". Walking the record gives that without changing feature 001's validation code.

## 9. Graph shape

- **Decision**: New graph `intake -> validate -> report -> END` in `validation_graph.py`, with state `folder`, `intake_response`, `validation_response`, `report`, `report_path`, `printed`. Feature 001's graph and CLI stay untouched.
- **Rationale**: No regression risk for feature 001; each graph stays tiny. The `validate` and `report` nodes call plain functions, so LangGraph appears only in the graph module.
- **Alternatives**: Extend feature 001's graph with optional nodes (changes working code and its tests).

## 10. Report file

- **Decision**: One JSON file per run, named `validation-report-YYYYMMDD-HHMMSS.json` in the reports folder (created if missing). If the name already exists (two runs in one second), add `-1`, `-2` and so on, never overwrite (SC-007). The clock is passed in as a function so tests can fix the time. Written as UTF-8 with `ensure_ascii=False` and `indent=2`.
- **Rationale**: Spec FR-010 and SC-007.

## 11. Console output

- **Decision**: Print a short summary: counts line, one line per invalid claim listing its invalid field paths, and `Report saved: <path>`. The full JSON is in the file, not repeated on the console.
- **Rationale**: Spec FR-010 (summary on console, full report in the file).

## 12. Exit codes

- **Decision**: `0` success (even if some claims are invalid, since the report is the result); `1` claims folder not found; `2` configuration error (model or key missing); `3` reference database missing or a table or column missing.
- **Rationale**: Extends feature 001's codes (1 and 2) without changing them.

## 13. Folder name

- **Decision**: Folder handling is unchanged from feature 001: command-line argument, else `input-folder` in `.env`, else the project fallback. This feature's request names `...\Documents\claims_intake`; set `input-folder` to whichever folder holds the claims.
- **Rationale**: Spec Assumptions; avoids a second folder setting.

## 14. Seed data

- **Decision**: `seed_reference.py` creates the three tables and inserts a small set of synthetic rows that match the synthetic sample claims used for demos, plus a few rows with deliberate differences for testing. `python -m claims.seed_reference [path]` writes a persistent file; its functions also accept a connection for in-memory tests. It refuses to overwrite an existing database file unless `--force` is passed.
- **Rationale**: The tables are populated outside the feature (spec Assumptions), but demos and tests need synthetic rows. The overwrite guard protects a real database.
