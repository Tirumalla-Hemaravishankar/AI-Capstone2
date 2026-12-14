---

description: "Task list for the Claim Intake Agents feature"
---

# Tasks: Claim Intake Agents

**Input**: Design documents from `/specs/001-claim-intake/`

**Prerequisites** (Phase 8 uses the 2026-12-14 revisions): plan.md, spec.md, research.md, data-model.md, contracts/cli.md, contracts/agents.md, quickstart.md

**Tests**: Required. Spec FR-011 and Constitution Principle III require basic tests for every agent (success path plus at least one failure case) with no live LLM calls.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2)
- Paths are relative to the repository root (single project, `src/` layout)

## Decisions used by these tasks (open items in checklists/input-folder.md)

- Default input folder is `documents/claims_intake`, resolved against the current working directory (run commands from the repository root).
- If the folder (default or user-supplied) does not exist, the CLI prints `Error: folder not found: <path>` and exits with code 1. It does not create the folder.
- `documents/claims_intake/` is committed to git and holds only synthetic sample claims.
- `.md` matching is case-insensitive; files starting with `.` or `~` are skipped; files are read as UTF-8.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and tooling

- [X] T001 Create `pyproject.toml` at repository root: project name `claims`, `requires-python = ">=3.11"`, `src/` layout package `claims`, dependencies `langchain`, `langchain-openai`, `langgraph`, `python-dotenv`; dev dependency group with `pytest` and `ruff`; `[tool.pytest.ini_options]` with `testpaths = ["tests"]` and `pythonpath = ["src"]`; `[tool.ruff]` with `line-length = 100`, `target-version = "py311"` and `[tool.ruff.lint] select = ["E", "F", "I", "UP", "B"]`
- [X] T002 Create package folders and empty init files: `src/claims/__init__.py`, `src/claims/agents/__init__.py`, `tests/__init__.py`, `tests/fixtures/` (each init file has a one-line module docstring)
- [X] T003 [P] Create or update `.gitignore` at repository root with `.env`, `.env.*`, `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `dist/`, `*.egg-info/`, `.pytest_cache/`, `.ruff_cache/`, `.DS_Store`, `Thumbs.db`
- [X] T004 Run `uv sync` and confirm `uv run python -c "import langchain, langgraph, dotenv"` succeeds

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Data models, configuration and validation that both stories depend on

**CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 [P] Create Pydantic models in `src/claims/models.py` per data-model.md: `ClaimExtraction` (all fields optional: `claim_id`, `member_id`, `member_name`, `member_dob`, `provider_name`, `provider_npi`, `date_of_service`, `billed_amount` as `str | None`; `diagnosis_codes` and `procedure_codes` as `list[str]` defaulting to empty list; add a `Field(description=...)` to each field to guide the LLM); `ClaimRecord` (`source_file: str`, the same claim fields with `member_dob` and `date_of_service` as `YYYY-MM-DD` strings or None, `billed_amount: float | None`, `status: Literal["valid", "invalid"]`, `problems: list[str]`); `IntakeResponse` (`folder: str`, `claims: list[ClaimRecord]`, `files_read: int`, `valid_count: int`, `invalid_count: int`)
- [X] T006 [P] Create `src/claims/config.py` with `load_settings(env_path: Path = Path(".env")) -> Settings` that reads the file with `dotenv_values()` and returns a dataclass `Settings(model: str, api_key: str, base_url: str | None)` from keys `model`, `api-key` and optional `base-url`; raise `ConfigError(f"missing '{key}' in .env")` naming only the key, never the value, when a key is missing or empty
- [X] T007 [P] Write tests in `tests/test_validation.py` for `validate_extraction`: a complete extraction returns `status == "valid"` and empty `problems`; missing `member_id` gives problem `member_id: missing`; no procedure codes gives `procedure_codes: missing`; `billed_amount "$1,250.00"` becomes `1250.0`; `billed_amount "abc"` and `"-5"` are invalid; `date_of_service "02/30/2026"` is invalid; `"03/15/2026"` and `"2026-03-15"` both become `"2026-03-15"`; `provider_npi "12345"` is invalid
- [X] T008 Implement `validate_extraction(extraction: ClaimExtraction, source_file: str) -> ClaimRecord` in `src/claims/validation.py` so T007 passes. Rules quoted from data-model.md: "Required: `claim_id`, `member_id`, `provider_npi`, `date_of_service`, at least one `procedure_codes` entry, `billed_amount`." "`date_of_service`, `member_dob`: must parse as a real date; stored as `YYYY-MM-DD`." (accept `YYYY-MM-DD`, `MM/DD/YYYY` and `Month D, YYYY`) "`billed_amount`: strip `$` and `,`, must be a number >= 0." "`provider_npi`: exactly 10 digits." "`status` is `valid` only when `problems` is empty." Each problem string has the form `<field>: <reason>`. Also add `invalid_record(source_file: str, reason: str) -> ClaimRecord` for files that could not be read or extracted
- [X] T009 [P] Write tests in `tests/test_config.py`: a temp `.env` with `model` and `api-key` returns `Settings` with `base_url is None`; adding `base-url` sets `base_url`; a temp `.env` missing `api-key` raises `ConfigError` whose message contains `api-key` and does not contain the model value

**Checkpoint**: `uv run pytest tests/test_validation.py tests/test_config.py` passes

---

## Phase 3: User Story 1 - Convert claim documents to JSON (Priority: P1) MVP

**Goal**: The Intake Agent reads every `.md` file in a folder and returns an `IntakeResponse` with one validated `ClaimRecord` per file.

**Independent Test**: Call `run_intake(folder, fake_extract)` on `tests/fixtures/` copies in a temp folder and check record count, field values, status and problems, with no LLM.

### Tests for User Story 1

- [X] T010 [P] [US1] Create synthetic test fixtures: `tests/fixtures/claim_complete.md` (all fields as labeled lines), `tests/fixtures/claim_missing_member.md` (no member ID), `tests/fixtures/claim_empty.md` (empty file), `tests/fixtures/notes.txt` (must be ignored)
- [X] T011 [US1] Write tests in `tests/test_intake_agent.py` using a fake extractor (a function that returns a fixed `ClaimExtraction` keyed by text content, and one that raises `RuntimeError`): (a) folder with one complete file returns one valid record with `source_file == "claim_complete.md"`; (b) three `.md` files return three records sorted by file name and `.txt` is not counted; (c) missing member ID gives an invalid record with `member_id: missing`; (d) empty file gives an invalid record and the extractor is not called for it; (e) extractor raising for one file marks only that file invalid and other files are still processed; (f) empty folder returns `files_read == 0`; (g) missing folder raises `FileNotFoundError`; (h) a file in a subfolder is not read

### Implementation for User Story 1

- [X] T012 [US1] Implement `run_intake(folder: Path, extract: Extractor) -> IntakeResponse` in `src/claims/agents/intake_agent.py` per contracts/agents.md: define `Extractor = Callable[[str], ClaimExtraction]`; list files directly in `folder` whose suffix lowercased is `.md`, skipping names starting with `.` or `~`, sorted by name; read as UTF-8; empty or unreadable file -> `invalid_record`; call `extract(text)` inside `try/except Exception` and on failure use `invalid_record(name, f"extraction failed: {type(exc).__name__}")`; otherwise `validate_extraction`; compute counts; raise `FileNotFoundError` if `folder` is not a directory. Never log claim contents. Module docstring describes the agent
- [X] T013 [US1] Implement `build_extractor(model: str, api_key: str, base_url: str | None) -> Extractor` in `src/claims/llm.py`: `ChatOpenAI(model=model, api_key=api_key, base_url=base_url, temperature=0)`, then `.with_structured_output(ClaimExtraction, method="function_calling")`; prompt tells the model it is extracting fields from one synthetic health insurance claim document, must copy values exactly as written, must leave a field empty when it is not present and must not guess. This is the only module that imports LangChain model code
- [X] T014 [P] [US1] Create synthetic sample claims in `documents/claims_intake/`: `claim_001.md` (labeled lines), `claim_002.md` (Markdown table layout), `claim_003.md` (headings layout), `claim_004.md` (missing member ID, so it shows as invalid). Use made-up names, IDs and NPIs only

**Checkpoint**: `uv run pytest tests/test_intake_agent.py` passes; User Story 1 is usable on its own from Python

---

## Phase 4: User Story 2 - Hand off and print the results (Priority: P2)

**Goal**: The Intake Agent's response flows through a LangGraph graph to the Output Agent, which prints each claim and a summary; one CLI command runs everything.

**Independent Test**: Call `run_output(prepared_response, write=collector)` with a hand-built `IntakeResponse` and check the text; run the graph with a fake extractor and check final state.

### Tests for User Story 2

- [X] T015 [P] [US2] Write tests in `tests/test_output_agent.py`: (a) two valid claims print two blocks starting `=== <source_file> (valid) ===` with indented JSON and end with `Summary: 2 files, 2 valid, 0 invalid`; (b) one valid and one invalid claim prints the invalid claim's `problems`; (c) an empty response prints `Summary: 0 files, 0 valid, 0 invalid`; (d) `run_output` returns the same text it passed to `write`
- [X] T016 [P] [US2] Write tests in `tests/test_graph.py`: build the graph with a fake extractor and a collecting `write`, invoke with `{"folder": <temp folder with fixtures>}`, and assert the final state has `intake_response` with the right counts and `printed` containing the summary line
- [X] T017 [P] [US2] Write tests in `tests/test_cli.py` for `main(argv)` with `build_extractor` and `load_settings` patched via `monkeypatch`: (a) missing folder prints `Error: folder not found: <path>` to stderr and returns 1; (b) `ConfigError` prints `Error: missing 'api-key' in .env` and returns 2; (c) valid folder returns 0 and stdout contains `Summary:`; (d) no argument uses `documents/claims_intake`

### Implementation for User Story 2

- [X] T018 [US2] Implement `run_output(response: IntakeResponse, write: Callable[[str], None] = print) -> str` in `src/claims/agents/output_agent.py` per contracts/cli.md: for each claim a header `=== {source_file} ({status}) ===` then `json.dumps(claim.model_dump(), indent=2)`, then `Summary: {files_read} files, {valid_count} valid, {invalid_count} invalid`; call `write` once with the full text and return it
- [X] T019 [US2] Implement `build_graph(extract: Extractor, write: Callable[[str], None] = print)` in `src/claims/graph.py`: `IntakeState` TypedDict with `folder: str`, `intake_response: IntakeResponse`, `printed: str`; node `intake` calls `run_intake(Path(state["folder"]), extract)`; node `output` calls `run_output(state["intake_response"], write)`; edges `START -> intake -> output -> END`; return the compiled graph
- [X] T020 [US2] Implement `main(argv: list[str] | None = None) -> int` in `src/claims/cli.py` with `argparse` (optional positional `folder`, default `documents/claims_intake`): check folder exists first (exit 1 with `Error: folder not found: <path>` on stderr), then `load_settings()` (exit 2 on `ConfigError`), then `build_extractor`, `build_graph(...).invoke({"folder": folder})`, return 0. Add `if __name__ == "__main__": raise SystemExit(main())` so `python -m claims.cli` works

**Checkpoint**: `uv run pytest` passes; `uv run python -m claims.cli` prints the sample claims (needs a valid `.env`)

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T021 [P] Update `README.md` with a short "Claim intake" section: install (`uv sync`), `.env` keys (`model`, `api-key`, `base-url`), run command, test and lint commands (from quickstart.md)
- [X] T022 Run `uv run ruff format .` and `uv run ruff check .`; fix every reported issue in `src/` and `tests/`
- [X] T023 Run `uv run pytest` and confirm all tests pass without network access
- [X] T024 Run quickstart.md steps 3 and 5 by hand: default folder run, empty folder (exit 0, `0 files`), missing folder (exit 1); confirm no claim contents or API key appear in any log output. (2026-12-10: empty folder and missing folder checks pass; default-folder run reached OpenRouter but every file failed with OpenAIAuthenticationError, so a successful live extraction is not yet verified. After Phase 6 (Groq): 4 files, 3 valid, 1 invalid, matching the samples; only file names and error types are logged)

---

## Phase 6: Switch the model provider to Groq (plan update 2026-12-10)

**Purpose**: The `.env` key is a Groq API key. Replace the OpenAI-compatible client and the `base-url` setting with `ChatGroq` (see research.md section 2).

- [X] T025 In `pyproject.toml` replace dependency `langchain-openai` with `langchain-groq`, then run `uv sync` and confirm `uv run python -c "import langchain_groq"` succeeds
- [X] T026 [P] Update `src/claims/config.py`: `Settings` becomes `Settings(model: str, api_key: str)` (repr still masks the key); remove `base-url` handling; update `tests/test_config.py` (drop `test_loads_base_url`; add a test that an extra `base-url` key in `.env` is ignored)
- [X] T027 Update `src/claims/llm.py`: `build_extractor(model: str, api_key: str) -> Extractor` using `ChatGroq(model=model, api_key=api_key, temperature=0)` and `.with_structured_output(ClaimExtraction, method="function_calling")`; keep the same system prompt
- [X] T028 Update `src/claims/cli.py` to call `build_extractor(settings.model, settings.api_key)` and update `tests/test_cli.py` fake `Settings("m", "k")`
- [X] T029 [P] Update `README.md` Configure section: keys `model` and `api-key` (Groq API key) only; note that `base-url` is no longer used
- [X] T030 Run `uv run ruff format .`, `uv run ruff check .`, `uv run pytest`; all must pass

**Checkpoint**: then complete T024 (live run on `documents/claims_intake` returns extracted claims instead of authentication errors)

---

## Phase 7: Whole-file conversion, read-only input (spec revision FR-002, 2026-12-10)

**Purpose**: Prove that each `.md` file is converted as a whole into exactly one record and that the input folder is never changed. Spec FR-002: "A claim file MUST NOT be divided into multiple `.md` files or into multiple records, and the system MUST NOT create, split or modify any `.md` file in the input folder."

**Independent Test**: `uv run pytest tests/test_intake_agent.py` passes with the new tests, using a fake extractor (no LLM).

- [X] T031 [P] [US1] Create synthetic fixture `tests/fixtures/claim_long_sections.md`: one claim (claim ID `CLM-T005`) spread across several `##` headings, a Markdown table and a horizontal rule (`---`), so that a naive splitter would cut it into pieces
- [X] T032 [US1] Add test `test_long_file_is_one_record` in `tests/test_intake_agent.py`: copy `claim_long_sections.md` into `tmp_path`, run `run_intake` with a fake extractor that records every text it receives; assert the extractor was called exactly once, the text it received equals the file's full contents, and `response.files_read == 1` with one record whose `source_file == "claim_long_sections.md"`
- [X] T033 [US1] Add test `test_input_folder_is_not_modified` in `tests/test_intake_agent.py`: copy `claim_complete.md`, `claim_missing_member.md` and `claim_long_sections.md` into `tmp_path`, snapshot `{name: bytes}` for every file in the folder, run `run_intake`, and assert the folder holds the same file names with identical bytes (no files created, split, renamed or changed)
- [X] T034 Run `uv run ruff format .`, `uv run ruff check .` and `uv run pytest`; all must pass (no production code change is expected; if T032 or T033 fails, fix `src/claims/agents/intake_agent.py` so it reads each file once, whole, and never writes)

---

## Phase 8: Validate every field (spec revision FR-012, 2026-12-14)

**Purpose**: Check the value of every claim field that is present, not only the required ones. Spec FR-012: "The Intake Agent MUST check the value of every claim field that is present, required or not, using the rules in the Field Validation Rules table. Each problem MUST name the field and the reason, and all problems in a record MUST be reported together. Field checks MUST be plain code, not left to the AI model." Design: research.md section 8. Covers Story 1 acceptance scenarios 4 and 5 and SC-006.

**Independent Test**: `uv run pytest tests/test_validation.py tests/test_intake_agent.py` passes, with a fixed `today` and a fake extractor (no LLM, no dependence on the run date).

### Tests for FR-012

- [X] T035 [P] [US1] Add FR-012 tests to `tests/test_validation.py`. Add `from datetime import date` and `TODAY = date(2026, 12, 14)`, and pass `today=TODAY` in every new test. Keep the existing `make_extraction` defaults (they already pass every rule) and add one passing and one failing case per rule, asserting the exact problem text:
  - `claim_id`: `"CLM-1001"` passes; `"CLM 1001"` and a 31-character value fail with `claim_id: only letters, digits and hyphens, up to 30 characters`
  - `member_id`: `"MBR-0001"` passes; `"MBR#0001"` fails with `member_id: only letters, digits and hyphens, up to 30 characters`
  - `member_name`: `"Mary-Ann O'Neil Jr."` passes; `"12345"` and `"Jane3 Doe"` fail with `member_name: only letters, spaces, hyphens, apostrophes and periods, with at least one letter`
  - `provider_name`: `"St. Mary's Clinic #2"` passes; `"12345"` fails with `provider_name: must contain a letter`
  - `member_dob`: `"2026-12-15"` fails with `member_dob: in the future`; `"2026-03-16"` with `date_of_service "2026-03-15"` fails with `member_dob: after date_of_service`; an unparseable `date_of_service` with a valid DOB does not add `member_dob: after date_of_service`
  - `date_of_service`: `"2026-12-14"` (equal to `today`) passes; `"2026-12-15"` fails with `date_of_service: in the future`
  - `diagnosis_codes`: `["J02.9", "S93.401A", "m54.50", "R51"]` passes and is stored as `["J02.9", "S93.401A", "M54.50", "R51"]`; `["12345"]` fails with `diagnosis_codes: 12345 is not a valid ICD-10 code`; `["J209"]` fails (period required, research.md section 8 "Known limit")
  - `procedure_codes`: `["99213", "0001F", "j1100"]` passes and is stored as `["99213", "0001F", "J1100"]`; `["9921"]` and `["ABCDE"]` fail with `procedure_codes: <code> is not a valid CPT or HCPCS code`
  - `billed_amount`: `"0"` and `"$0.00"` fail with `billed_amount: must be greater than zero`; `"0.01"` passes
  - Optional fields left out (`member_name=None`, `member_dob=None`, `provider_name=None`, `diagnosis_codes=[]`) give `status == "valid"`
  - Placeholders: `member_name="N/A"` and `diagnosis_codes=["unknown"]` give `status == "valid"` with those values treated as missing
  - All problems together: an extraction with a bad `claim_id`, bad `diagnosis_codes` and zero `billed_amount` returns exactly three problems, one per field
- [X] T036 [P] [US1] Add test `test_bad_optional_fields_make_record_invalid` in `tests/test_intake_agent.py`: in `tmp_path` write one `.md` file; use a fake extractor returning the `COMPLETE` extraction with `diagnosis_codes=["12345"]` and `member_dob="2026-03-16"` (after its `date_of_service "2026-03-15"`); assert `response.invalid_count == 1` and the record's `problems` contains both `diagnosis_codes: 12345 is not a valid ICD-10 code` and `member_dob: after date_of_service` (spec Story 1 scenarios 4 and 5)

### Implementation for FR-012

- [X] T037 [US1] Extend `src/claims/validation.py` so T035 and T036 pass, using only `re` and `datetime` (no new dependency):
  - Change the signature to `validate_extraction(extraction: ClaimExtraction, source_file: str, today: date | None = None) -> ClaimRecord`; use `date.today()` when `today` is `None`. `src/claims/agents/intake_agent.py` keeps calling it without `today`
  - Add one small private check function per field, each returning `list[str]` of problems in the form `"<field>: <reason>"`; `validate_extraction` runs them all and joins the lists so every problem is reported together. Run a check only when the value is present after `_clean` (placeholders such as "N/A" count as missing)
  - Rules, quoted from data-model.md:
    - "`claim_id`, `member_id`: letters, digits and hyphens only, 1 to 30 characters." Pattern `^[A-Za-z0-9-]{1,30}$`
    - "`member_name`: letters, spaces, hyphens, apostrophes and periods only, with at least one letter." Pattern `^[A-Za-z .'-]+$` plus a letter check
    - "`provider_name`: at least one letter."
    - "`date_of_service`, `member_dob`: must parse as a real date; stored as `YYYY-MM-DD`. Neither may be after today; `member_dob` may not be after `date_of_service`." Compare DOB to DOS only when both parse
    - "`diagnosis_codes`: each upper-cased and in ICD-10 format (for example `J20.9`)." Pattern `^[A-Z][0-9][A-Z0-9](\.[A-Z0-9]{1,4})?$`
    - "`procedure_codes`: each upper-cased and a CPT code (`99213`, `0001F`) or HCPCS code (`J1100`)." Patterns `^\d{5}$`, `^\d{4}[A-Z]$`, `^[A-Z]\d{4}$`
    - "`billed_amount`: strip `$` and `,`, must be a number greater than 0." Keep `parse_amount` returning any finite non-negative number; add the zero check as its own rule so the message is `billed_amount: must be greater than zero`
    - "`provider_npi`: exactly 10 digits." (unchanged)
  - Store diagnosis and procedure codes upper-cased in the `ClaimRecord`
  - Keep functions small with type hints; compile the regex patterns once as module constants; update the module docstring to mention FR-012

### Samples and verification

- [X] T038 [P] [US1] Create synthetic sample `documents/claims_intake/claim_005.md` (labeled-lines layout like `claim_001.md`) with every required field valid but two bad optional values: diagnosis code `12345` and a date of birth after the date of service. Use made-up names, IDs and NPIs only
- [X] T039 Run `uv run ruff format .`, `uv run ruff check .` and `uv run pytest`; all must pass. If an existing test breaks, fix the code unless the test asserted behavior FR-012 changes on purpose (only a zero billed amount, which is now invalid)
- [X] T040 Run `uv run python -m claims.cli` (needs a valid `.env`) and confirm the summary reads `5 files, 3 valid, 2 invalid` and `claim_005.md` lists both its problems. Confirm no claim contents or API key appear in any log output

**Checkpoint**: FR-012 done; SC-002 and SC-006 met

---

## Phase 9: Default folder from `.env` (user request 2026-12-14)

**Purpose**: Use `C:\Users\<user>\Documents\claims_intake` (from checklists/external-folder.md) as the default folder without hard-coding a user-specific path (external-folder.md CHK010, CHK019). Order: command-line argument, then `input-folder` in `.env` (or `CLAIMS_INPUT_FOLDER`), then `documents/claims_intake`.

- [X] T041 [US2] Add `load_input_folder(env_path: Path | None = None) -> Path | None` to `src/claims/config.py` reading `input-folder` from `.env`, falling back to the `CLAIMS_INPUT_FOLDER` environment variable; share `.env` reading with `load_settings` through a private `_read_env` helper
- [X] T042 [US2] In `src/claims/cli.py` drop the argparse default and resolve the folder as `args.folder`, else `load_input_folder()`, else `documents/claims_intake`; update the help text
- [X] T043 [P] [US2] Tests: in `tests/test_config.py` (value from `.env`, not set, environment variable) and in `tests/test_cli.py` (`.env` folder used when no argument, argument overrides it, missing `.env` folder exits 1); patch `load_input_folder` in the CLI `fake_backend` fixture so a developer's real `.env` never leaks into tests
- [X] T044 [P] Update `README.md`, `specs/001-claim-intake/quickstart.md`, `specs/001-claim-intake/contracts/cli.md` and spec FR-001 to describe the new default order
- [X] T045 Add `input-folder` to the local, git-ignored `.env`; run `uv run ruff format .`, `uv run ruff check .`, `uv run pytest` (77 passed)

---

## Phase 10: Nested claim schema (spec Clarifications 2026-12-14, plan revision)

**Purpose**: Replace the flat Claim Record with the nested claim schema plus a top-level `intake` block. Intake fills only the fields it owns; claim `status`, every `line_items[].adjudication` and the `totals` other than `total_billed` are always `null` (spec Clarifications Q1). Design: research.md section 9, data-model.md (revised 2026-12-14), spec Field Validation Rules table.

**Independent Test**: `uv run pytest` passes offline with fake extractors returning nested `ClaimExtraction` objects; `uv run python -m claims.cli documents/claims_intake` prints every claim in the nested shape.

### Foundational for Phase 10 (blocks US1 and US2 work below)

- [X] T046 [P] Write `tests/test_rules.py` for the new `src/claims/rules.py`: `parse_date` accepts `2026-11-15`, `11/15/2026`, `November 15, 2026` and rejects `02/30/2026`; `parse_amount` turns `$1,250.00`, `₹1,200.00`, `Rs. 950`, `INR 2150` into numbers and rejects `abc`, `-5`, `inf`, `nan`; `parse_quantity` accepts `1` and `3` and rejects `0`, `1.5`, `-2`; `parse_bool` maps `true`, `Yes`, `In network` to `True` and `false`, `no`, `Out of network` to `False` and returns `None` for `maybe`; `clean` returns `None` for `N/A`, `unknown`, `-`, blank; the ID pattern accepts `CLM-2026-00001` and rejects `CLM 1` and 31 characters; ICD-10 accepts `J06.9`, `S93.401A`, `R51` and rejects `12345`, `J209`; CPT accepts `99213`, `0001F`; HCPCS accepts `J1100`; ISO 4217 accepts `INR`, `USD` and rejects `RUPEE`, `in`; ISO 3166 alpha-2 accepts `IN`, `US` and rejects `IND`
- [X] T047 Create `src/claims/rules.py` so T046 passes: move `DATE_FORMATS`, `PLACEHOLDER_VALUES`, `parse_date`, `parse_amount` and `_clean` (renamed `clean`) out of `src/claims/validation.py`; extend `parse_amount` to strip `$`, `₹`, `Rs.`, `INR` and `,` (data-model.md: "Amounts strip currency symbols (`$`, `₹`, `Rs.`, `INR`) and `,` before parsing"); add `parse_quantity(value: str) -> int | None` (whole number greater than zero), `parse_bool(value: str) -> bool | None` (research.md section 9 "Booleans"); add compiled module constants `ID_PATTERN` `^[A-Za-z0-9-]{1,30}$`, `PERSON_NAME_PATTERN` `^[A-Za-z .'-]+$`, `ICD10_PATTERN` `^[A-Z][0-9][A-Z0-9](\.[A-Z0-9]{1,4})?$`, `CPT_PATTERNS` (`^\d{5}$`, `^\d{4}[A-Z]$`), `HCPCS_PATTERN` `^[A-Z]\d{4}$`, `CURRENCY_PATTERN` `^[A-Z]{3}$`, `COUNTRY_PATTERN` `^[A-Z]{2}$`; plus `has_letter(value: str) -> bool`. Module docstring; type hints; no LangChain import
- [X] T048 Rewrite `src/claims/models.py` per data-model.md (revised 2026-12-14). Extraction side, every scalar `str | None = None` with a `Field(description=...)` that guides the LLM, lists default to empty: `ExtractedPolicy`, `ExtractedAddress`, `ExtractedPatient` (with `policy`), `ExtractedProvider` (with `address`), `ExtractedDiagnosis`, `ExtractedLineItem` (`diagnosis_pointers: list[str]`), `ClaimExtraction` (claim fields, `patient`, `provider`, `diagnoses`, `line_items`, `total_billed`); "There are no adjudication, claim `status` or payment totals fields, so the model cannot fill them." Record side, in schema key order with `intake` first: `IntakeInfo` (`source_file: str`, `status: Literal["valid", "invalid"]`, `problems: list[str]`), `Policy`, `Address`, `Patient`, `Provider` (`in_network: bool | None`), `Diagnosis` (`sequence: int`, `code_system: str`, `code`, `description`), `Adjudication` (`allowed_amount`, `deductible_applied`, `copay_applied`, `plan_paid`, `patient_responsibility` as `float | None`, `adjustment_reason_codes: list[str]`), `LineItem` (`line_number: int`, `service_code_system`, `service_code`, `description`, `quantity: int | None`, `unit_charge`, `total_charge` as `float | None`, `diagnosis_pointers: list[int]`, `adjudication: Adjudication | None = None`), `Totals` (all four `float | None = None`), `ClaimRecord` (`intake`, `claim_id`, `claim_type`, `status: str | None = None`, `submitted_date`, `service_date_start`, `service_date_end`, `currency`, `patient: Patient | None`, `provider: Provider | None`, `diagnoses`, `line_items`, `totals: Totals`). `IntakeResponse` unchanged

**Checkpoint**: `uv run pytest tests/test_rules.py` passes (other tests are expected to fail until US1 and US2 tasks below are done)

### User Story 1: convert claim documents to the nested schema

- [X] T049 [US1] Rewrite `tests/test_validation.py` for the nested schema. Build a `make_extraction(**overrides)` helper returning a complete synthetic `ClaimExtraction` modelled on the spec example (claim `CLM-2026-00001`, currency `INR`, patient `PAT-10492` with policy, provider `PRV-5555` with `npi_or_reg_id` `REG-TS-55412` and address with country `IN`, diagnoses `J06.9` and `R50.9`, two line items `99213` 1 x 1200.00 = 1200.00 pointing to 1 and 2, and `87880` 1 x 950.00 = 950.00 pointing to 1, `total_billed` `2150.00`, `service_date_start` `2026-11-15`, `submitted_date` `2026-11-18`) and pass `today=date(2026, 12, 14)`. Cover with exact problem text, using full field paths with 1-based positions:
  - complete extraction is valid; `intake.source_file` is set; `status`, every `line_items[].adjudication`, `totals.total_allowed`, `totals.total_plan_paid`, `totals.total_patient_responsibility` are `None`
  - each required field missing gives `<path>: missing`: `claim_id`, `service_date_start`, `currency`, `patient.patient_id` (also when `patient` is `None`), `provider.npi_or_reg_id`, `line_items` (empty list), `line_items[1].service_code`, `line_items[1].total_charge`, `totals.total_billed`
  - one failing value per rule in the spec table: `claim_id` `CLM 1`; `currency` `RUPEE`; `submitted_date` before `service_date_start`; `service_date_end` before start; `service_date_start` `2026-12-15` (`in the future`); `patient.date_of_birth` after `service_date_start`; `patient.name` `12345`; `patient.policy.policy_number` `POL#1`; `patient.policy.copay_percentage` `150`; `patient.policy.deductible_remaining` `-1`; `provider.npi_or_reg_id` `12345` (all digits but not 10) while `REG-TS-55412` and `1003000126` pass; `provider.in_network` `maybe`; `provider.address.country` `IND`; `diagnoses[1].code` `12345` (`12345 is not a valid ICD-10 code`); `line_items[1].service_code` `9921` with system `CPT` (`9921 is not a valid CPT code`); system `OTHER` with code `ABC.123` passes; `line_items[1].quantity` `0`; `line_items[1].total_charge` `0`; `line_items[2].diagnosis_pointers` `[3]` (`3 does not match a diagnosis sequence`)
  - money checks: line 1 with quantity `2`, unit charge `1200.00`, total charge `1200.00` gives `line_items[1].total_charge: 1200.00 does not equal quantity x unit_charge 2400.00`; `total_billed` `2100.00` gives `totals.total_billed: 2100.00 does not equal sum of line totals 2150.00`; differences of 0.01 or less pass; the per-line check is skipped when `quantity` or `unit_charge` is missing
  - normalization: dates to `YYYY-MM-DD`; codes and `currency`/`country` upper-cased; missing `sequence`/`line_number` numbered 1, 2 in order; diagnosis without `code_system` becomes `ICD-10`; line without system and code `J1100` becomes `HCPCS`, code `99213` becomes `CPT`, code `ABC` gives `line_items[1].service_code: ABC is not a valid CPT or HCPCS code`; `in_network` `Yes` becomes `True`
  - placeholders (`N/A`, `unknown`) in optional fields count as missing and keep the claim valid
  - several bad fields are all reported together, in schema order
  - `invalid_record("empty.md", "file is empty")` has only `intake` filled
- [X] T050 [US1] Rewrite `src/claims/validation.py` so T049 passes, using helpers from `src/claims/rules.py`. Public API: `validate_extraction(extraction: ClaimExtraction, source_file: str, today: date | None = None) -> ClaimRecord` and `invalid_record(source_file: str, reason: str) -> ClaimRecord`. Structure (research.md section 9 "Module split"): one private function per section, `_claim`, `_patient`, `_provider`, `_diagnoses`, `_line_items`, `_totals`, each returning its normalized part plus `list[str]` problems with full paths; `validate_extraction` joins them in schema order. Apply the spec's Field Validation Rules table exactly (required: "`claim_id`, `service_date_start`, `currency`, `patient.patient_id`, `provider.npi_or_reg_id`, at least one line item with `service_code` and `total_charge`, and `totals.total_billed`"); money checks "within 0.01" (research.md section 9 "Money checks"); never set `status`, `adjudication` or totals other than `total_billed`. Keep functions small with type hints; update the module docstring
- [X] T051 [US1] Update `tests/test_intake_agent.py` for the nested models: `COMPLETE` and `MISSING_MEMBER` (rename `MISSING_PATIENT`, with `patient.patient_id=None`) become nested `ClaimExtraction` objects that pass every rule; assertions read `record.intake.source_file`, `record.intake.status`, `record.intake.problems`; the missing-patient test expects `patient.patient_id: missing`; `test_bad_optional_fields_make_record_invalid` uses `diagnoses[1].code` `12345` and `patient.date_of_birth` after `service_date_start` and expects `diagnoses[1].code: 12345 is not a valid ICD-10 code` and `patient.date_of_birth: after service_date_start`
- [X] T052 [US1] Update `src/claims/agents/intake_agent.py` so T051 passes: count valid and invalid from `record.intake.status`; keep reading each file once, whole, and never writing (FR-002); no other behavior change
- [X] T053 [US1] Update `SYSTEM_PROMPT` in `src/claims/llm.py`: the model extracts one synthetic claim into the nested fields; copy every value exactly as written (dates, amounts with symbols, codes); leave a field empty when it is not in the document and never guess; diagnosis and line-item lists keep document order; codes without descriptions in `code`, descriptions in `description`; do not calculate totals. Keep `method="json_schema"`
- [X] T054 [P] [US1] Rewrite the synthetic samples in `documents/claims_intake/` for the nested schema, all made-up names, IDs and addresses with a "Synthetic sample data" note: `claim_001.md` complete INR outpatient claim in labeled lines with two diagnoses and two line items (valid); `claim_002.md` USD claim in Markdown tables with a 10-digit NPI and one HCPCS line (valid); `claim_003.md` headings and prose layout, one line item (valid); `claim_004.md` no patient ID (invalid: `patient.patient_id: missing`); `claim_005.md` diagnosis code `12345` and date of birth after the service start date (invalid, two problems); `claim_006.md` total billed not equal to the sum of line totals (invalid: `totals.total_billed`). Expected run summary: `6 files, 3 valid, 3 invalid`

**Checkpoint**: `uv run pytest tests/test_rules.py tests/test_validation.py tests/test_intake_agent.py` passes

### User Story 2: print the nested results

- [X] T055 [P] [US2] Update `tests/test_output_agent.py`: build `ClaimRecord` objects with `intake=IntakeInfo(...)` and `totals=Totals()`; header lines are `=== <intake.source_file> (<intake.status>) ===`; printed JSON starts with the `intake` key, contains `"adjudication": null` for a line item and `"total_allowed": null`; summary line unchanged
- [X] T056 [US2] Update `src/claims/agents/output_agent.py` so T055 passes: header from `claim.intake.source_file` and `claim.intake.status`; body `json.dumps(claim.model_dump(mode="json"), indent=2, ensure_ascii=False)` so `null` fields print and names with non-ASCII characters stay readable
- [X] T057 [P] [US2] Update the fake extractions in `tests/test_graph.py` and `tests/test_cli.py` to nested `ClaimExtraction` objects that pass every rule (with `today` left at its default, use service dates in 2026 before December), and any assertions on record fields to `intake.*`

**Checkpoint**: `uv run pytest` passes

### Polish and verification

- [X] T058 [P] Update `README.md` "Claim intake" section: one paragraph on the nested output (`intake` block first; `status`, `adjudication` and payment totals are `null` until the adjudication and payment agents exist) and a link to the spec's Field Validation Rules table
- [X] T059 Run `uv run ruff format .`, `uv run ruff check .` and `uv run pytest`; all must pass
- [ ] T060 Live run `uv run python -m claims.cli documents/claims_intake` (needs a valid `.env`): confirm Groq returns the nested structured output, the summary is `6 files, 3 valid, 3 invalid`, every claim prints in the nested shape with `null` adjudication and payment fields, and stderr shows no claim contents or API key. If Groq rejects the nested JSON schema, record the error here and stop before changing the extraction method
- [X] T061 Only after the user confirms the files in the `.env` `input-folder` are synthetic: run `uv run python -m claims.cli` with no argument and confirm it reads that folder and prints nested claims (sends the files' text to Groq)

---

## Phase 11: Named claims folder (spec FR-001 revision 2026-12-14)

**Purpose**: The spec names `C:\Users\prakash.patil\Documents\claims_intake` as the claims folder. Phase 9 already makes it the default through `input-folder` in the local `.env` (plan revision, research.md section 10), so no production code changes. These tasks fix the sample that failed the last live run, align the docs and confirm the folder setting before the remaining live checks T060 and T061.

**Independent Test**: T064 prints the Documents folder path and `True` without calling the model; then T060 and T061 pass.

- [X] T062 [P] [US1] (Not applicable 2026-12-14: the user deleted the project's `documents/claims_intake` folder; not recreated.) In `documents/claims_intake/claim_003.md` replace "billed once at ₹2,400.00 for a line total of ₹2,400.00" with "billed with quantity 1 at ₹2,400.00 each, for a line total of ₹2,400.00", so the extracted quantity is a digit (research.md section 10 "Live-run note"). Change nothing else in the file
- [X] T063 [P] [US2] Align docs with FR-001: in `specs/001-claim-intake/quickstart.md` show the `.env` line as `input-folder='C:\Users\<user>\Documents\claims_intake'` and the run comment as "reads the claims folder from .env (Documents\claims_intake), else documents/claims_intake"; in `specs/001-claim-intake/contracts/cli.md` add that on the user's machine the default is `C:\Users\<user>\Documents\claims_intake` via `.env`. Use `<user>` in both, not the real user name
- [X] T064 [P] [US2] Confirm the folder setting without calling the model: run `uv run python -c "from claims.config import load_input_folder as f; p = f(); print(p, p.is_dir())"` and check it prints `C:\Users\prakash.patil\Documents\claims_intake True`; if not, fix the `input-folder` line in the local `.env` (never print other `.env` values)

**Checkpoint**: then run T060 (after T062) and T061 (after T064); the user has confirmed the files in the Documents folder are synthetic

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies
- **Foundational (Phase 2)**: depends on Setup; blocks both stories
- **US1 (Phase 3)**: depends on Foundational
- **US2 (Phase 4)**: depends on Foundational; `test_output_agent.py` and `output_agent.py` do not need US1, but `graph.py` and `cli.py` import `run_intake` and `build_extractor` from US1
- **Polish (Phase 5)**: depends on US1 and US2
- **Groq switch (Phase 6)**: depends on Phase 5 code; T024 is verified after Phase 6
- **FR-002 tests (Phase 7)**: depends on US1 (`run_intake`); T031 before T032 and T033; T034 last
- **FR-012 validation (Phase 8)**: depends on Phase 2 (`validation.py`) and US1 (`run_intake`); T035 and T036 before T037; T038 any time; T039 after T037; T040 last
- **Default folder (Phase 9)**: done
- **Named claims folder (Phase 11)**: T062, T063 and T064 are independent; T062 before T060; T064 before T061
- **Nested schema (Phase 10)**: T046 before T047; T047 and T048 block everything after them; US1 part: T049 before T050, T051 before T052, T053 and T054 any time after T048; US2 part: T055 before T056, T057 after T050; T058 any time; T059 after all code tasks; T060 after T059 and T062; T061 after T064, last, and only with user confirmation

### Within Each Story

- Tests are written first and fail before the implementation task
- T007 before T008; T011 before T012; T015 before T018; T016 before T019; T017 before T020
- T012 before T019; T013 before T020

### Parallel Opportunities

- Setup: T003 alongside T001/T002
- Foundational: T005, T006, T007, T009 (different files)
- US1: T010 and T014 (fixtures and samples) alongside each other
- US2: T015, T016, T017 (different test files)
- Polish: T021 alongside T022
- Phase 7: T031 (fixture) can be written alongside reading the existing tests; T032 and T033 edit the same file, so run them in sequence
- Phase 8: T035, T036 and T038 touch different files and can run together; T037 waits for T035 and T036
- Phase 11: T062, T063 and T064 touch different files and can run together
- Phase 10: T046 alongside T048; after T048, T049, T051, T053, T054, T055 and T058 touch different files and can run together

---

## Parallel Example: User Story 2

```bash
Task: "Write output agent tests in tests/test_output_agent.py"
Task: "Write graph tests in tests/test_graph.py"
Task: "Write CLI tests in tests/test_cli.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 Setup, then Phase 2 Foundational
2. Phase 3 (US1): Intake Agent converts `.md` claims to validated records
3. Stop and validate with `uv run pytest`

### Incremental Delivery

1. Setup + Foundational: models, config, validation tested
2. US1: Intake Agent working and tested (MVP)
3. US2: Output Agent, LangGraph hand-off and CLI
4. Polish: README, lint, full test run, manual quickstart check

---

## Notes

- [P] tasks touch different files and have no dependency on incomplete tasks
- All sample and fixture claims are synthetic; never add real member data or PHI
- Never print or log the API key or claim contents outside the Output Agent's intended stdout
- Commit after each phase
