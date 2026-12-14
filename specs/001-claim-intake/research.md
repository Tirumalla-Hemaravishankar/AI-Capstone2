# Research: Claim Intake Agents

## 1. Loading the model and API key from `.env`

- **Decision**: Read `.env` with `dotenv_values()` from `python-dotenv` and use the keys `model` and `groq-api-key` (the Groq API key; `api-key` is accepted as a fallback for older files). Any other keys in `.env` (for example a leftover `base-url`) are ignored.
- **Rationale**: The existing `.env` uses lowercase keys and a hyphen (`api-key`), which is not a valid shell variable name. `dotenv_values()` returns a dict, so the hyphenated key works without renaming. If either key is missing, the CLI stops with a clear message that names the missing key (never its value).
- **Alternatives considered**: `load_dotenv()` plus `os.environ` (works, but puts the key into the process environment for no benefit); renaming keys to `MODEL` / `API_KEY` (cleaner, but changes the user's file).

## 2. Creating the chat model

- **Decision**: Use `ChatGroq(model=model, api_key=api_key, temperature=0)` from `langchain-groq`. The model in `.env` is `openai/gpt-oss-120b`, which Groq serves under that exact name. Structured output uses `with_structured_output(ClaimExtraction, method="json_schema")`. Function calling was tried first, but the model sometimes called the tool `claim_extraction` instead of the registered `ClaimExtraction`, and Groq rejected the call (`400 tool_use_failed`); json_schema mode has no tool name and passed 12 of 12 live calls.
- **Rationale**: The user confirmed the key is a Groq key. `ChatGroq` knows Groq's endpoint, so no base URL setting is needed and a wrong URL cannot cause authentication failures.
- **Alternatives considered**: `ChatOpenAI` with `base-url=https://api.groq.com/openai/v1` (works, but adds a setting that can be wrong: the first live run failed with `OpenAIAuthenticationError` because `base-url` pointed at OpenRouter while the key is a Groq key); `init_chat_model("groq:...")` (same result with less explicit code).

## 3. Converting Markdown to JSON

- **Decision**: `chat_model.with_structured_output(ClaimExtraction)` where `ClaimExtraction` is a Pydantic model with every claim field optional. The prompt tells the model to copy values exactly as written, leave a field empty when it is not in the document and never guess.
- **Rationale**: Claim files may use labeled lines, headings or tables. An LLM handles layout variety; structured output guarantees the result fits the schema.
- **Alternatives considered**: Regex or Markdown parsing (brittle across layouts); asking for raw JSON text and parsing it (more failure modes).

## 4. Validation

- **Decision**: Validation is plain Python in `validation.py`, run after extraction: required fields present (claim ID, member ID, provider ID, date of service, at least one procedure code, billed amount), dates parse as real dates and become `YYYY-MM-DD`, billed amount is a non-negative number, provider ID is 10 digits.
- **Rationale**: Constitution says rules that can be code should be code. It also makes validation testable without an LLM.

## 8. Validating every field (FR-012, revision 2026-12-14)

- **Decision**: Add one small check function per field in `validation.py`, each returning a list of problem strings (`"<field>: <reason>"`). `validate_extraction` runs all of them and joins the results, so every problem is reported together. Checks run only when a value is present; a missing optional field is not a problem.
- **Patterns** (standard `re`, codes upper-cased first):
  - Claim ID, member ID: `^[A-Za-z0-9-]{1,30}$`
  - Member name: `^[A-Za-z .'-]+$` and at least one letter
  - Provider name: at least one letter (names like "St. Mary's Clinic #2" are allowed)
  - ICD-10 diagnosis code: `^[A-Z][0-9][A-Z0-9](\.[A-Z0-9]{1,4})?$`
  - Procedure code: CPT `^\d{5}$` or `^\d{4}[A-Z]$`, or HCPCS `^[A-Z]\d{4}$`
  - NPI: 10 digits (unchanged)
- **Dates**: date of service and date of birth must not be after `today`; date of birth must not be after date of service (only checked when both parse).
- **Billed amount**: must be greater than zero (was `>= 0`). `parse_amount` keeps returning any finite non-negative number; the zero check is a separate rule so the message can say "must be greater than zero".
- **Testable "today"**: `validate_extraction(extraction, source_file, today=None)` uses `date.today()` when `today` is `None`. The Intake Agent does not pass it; tests pass a fixed date.
- **Rationale**: Small per-field functions keep each rule readable and testable on its own; regex and `datetime` need no new dependency.
- **Alternatives considered**: Pydantic validators on `ClaimRecord` (would stop at construction and make "collect all problems" awkward); asking the LLM to validate (against the constitution, not repeatable); looking codes up in an ICD-10/CPT code list (needs licensed data and belongs to adjudication, per the spec's assumptions).
- **Known limit**: ICD-10 codes written without the period beyond three characters (for example `J209`) fail the format check, as the spec table requires the period. The LLM prompt already says to copy values as written, so this shows up as a clear problem rather than a silent change.

## 9. Nested claim schema (spec Clarifications 2026-12-14)

- **Decision: two model trees.** `ClaimExtraction` (what the LLM fills) mirrors the schema's nesting but holds only intake-owned fields, all optional, with values as written (dates, amounts, quantities, `in_network` as strings). `ClaimRecord` (what intake returns) has the full schema with normalized types, plus the `intake` object. Adjudication, claim `status` and totals other than `total_billed` are not in `ClaimExtraction` at all, so the model cannot invent them; `validate_extraction` sets them to `None`.
- **Rationale**: Keeps "copy as written, never guess" for the LLM and "normalize and check in code" for validation, as today (constitution: rules that can be code are code). Leaving adjudication fields out of the extraction schema is a stronger guarantee than a prompt instruction.
- **Alternatives considered**: One model for both (the LLM would see adjudication fields and could fill them); validating with Pydantic validators (stops at the first error and cannot produce `line_items[2].service_code` paths easily).
- **Structured output**: Keep `with_structured_output(ClaimExtraction, method="json_schema")` on `ChatGroq`; nested Pydantic models become a nested JSON schema. Verify with live runs on the sample claims during implementation (the earlier flat schema passed 12 of 12 live calls).
- **Field paths**: Problems use dotted paths with 1-based list positions, matching `line_number` and `sequence`, for example `line_items[2].service_code: 9921 is not a valid CPT code`, `patient.date_of_birth: after service_date_start`.
- **Missing numbering**: When the document does not number them, `diagnoses[].sequence` and `line_items[].line_number` are assigned 1, 2, 3 in document order, so `diagnosis_pointers` can still be checked.
- **Missing code systems**: A diagnosis without `code_system` is treated as `ICD-10` (the only system the spec allows for diagnoses). A line without `service_code_system` gets `CPT` or `HCPCS` if its code matches that format; otherwise it is a problem asking for a valid code or `OTHER`. This avoids silently passing a malformed code as `OTHER`.
- **Money checks**: Compare with `abs(a - b) <= 0.01` after parsing. A line total is checked only when `quantity` and `unit_charge` are both present and valid; `total_billed` is checked only when every line has a valid `total_charge`. Problem text names both amounts, for example `totals.total_billed: 2100.00 does not equal sum of line totals 2150.00`.
- **Booleans**: `in_network` accepts `true/false`, `yes/no`, `in network/out of network` (case-insensitive); anything else is a problem.
- **Module split**: Parsers and compiled patterns (`parse_date`, `parse_amount`, `parse_quantity`, `parse_bool`, ID, name, ICD-10, CPT, HCPCS, ISO 4217, ISO 3166 patterns) move to `rules.py`; `validation.py` keeps the record-building logic split into one function per section (`_claim`, `_patient`, `_provider`, `_diagnoses`, `_line_items`, `_totals`). Each returns its normalized part plus a list of problems.
- **Output**: `ClaimRecord.model_dump(mode="json")` keeps the schema's key order with `intake` first; `null` fields are printed so the shape is the same for every claim.
- **Out of scope (nested schema)**: Allowed-value lists for `claim_type`, `gender`, `settlement_mode` (spec: text as written); the patient responsibility formula (adjudication); code look-ups.

## 5. Connecting the two agents

- **Decision**: LangGraph `StateGraph` with state `{folder, intake_response, printed}` and two nodes, `intake` then `output`, then `END`. Each node calls the matching agent function.
- **Rationale**: Gives the explicit hand-off the spec asks for (FR-007) and is the natural place to add an adjudication node later.
- **Alternatives considered**: Calling one function after the other in `cli.py` (simpler, but the user asked for LangGraph); a ReAct tool-calling agent (unneeded: the steps are fixed, not chosen by the model).

## 6. Testing without a live LLM

- **Decision**: `run_intake(folder, extract)` takes the extractor as an argument. Tests pass a fake function that returns a fixed `ClaimExtraction` (or raises, to test the "model unavailable" case). The graph builder also accepts the extractor, so the graph test is offline too.
- **Rationale**: Meets constitution Principle III with no mocking library and no network.

## 7. Tooling

- **Decision**: `pyproject.toml` managed with `uv` (already used in the README). Dev tools: `pytest`, `ruff`.
- **Rationale**: Matches the existing setup; one file for dependencies and tool config.

## 10. Named claims folder (spec FR-001 revision 2026-12-14)

- **Decision**: Keep the folder in the local `.env` as `input-folder='C:\Users\prakash.patil\Documents\claims_intake'` (done in Phase 9), with `documents/claims_intake` as the fallback.
- **Rationale**: Meets FR-001 on the user's machine exactly; keeps the user name out of committed code and lets the CLI run on other machines (checklists/external-folder.md CHK010, CHK019).
- **Alternatives considered**: Hard-coding the path as `DEFAULT_FOLDER` in `cli.py` (same behavior locally, but commits a personal path and breaks elsewhere).
- **Live-run note**: Values are copied as written, so prose such as "billed once" gives a quantity of `once`, which fails the whole-number rule. Sample files should state numbers as digits; widening the rule to number words would need a spec change.
