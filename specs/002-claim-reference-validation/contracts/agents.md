# Agent and Module Contracts

## Reference database (`src/claims/reference_db.py`)

```python
def connect(path: str | Path = ":memory:", *, read_only: bool = True) -> sqlite3.Connection: ...
def check_schema(conn: sqlite3.Connection) -> None: ...  # raises ReferenceDbError
def find_patient(conn, patient_id: str) -> list[sqlite3.Row]: ...
def find_provider(
    conn, provider_id: str | None, npi_or_reg_id: str | None
) -> list[sqlite3.Row]: ...
def find_policy(conn, policy_number: str) -> list[sqlite3.Row]: ...
```

- `connect(":memory:")` returns a private in-memory database (tests). A file path opens `file:<path>?mode=ro` when `read_only` is true. A missing file raises `ReferenceDbError("reference database not found: <path>")`.
- `check_schema` raises `ReferenceDbError` naming the first missing table or column.
- Every `find_*` uses parameterized SQL and returns a list (empty means not found; more than one means duplicates). `find_provider` uses `provider_id` when given, else `npi_or_reg_id`.
- Rows use `sqlite3.Row`, so columns are read by name.

## Seed script (`src/claims/seed_reference.py`)

```python
def create_schema(conn: sqlite3.Connection) -> None: ...
def seed_demo_data(conn: sqlite3.Connection) -> None: ...  # synthetic rows only
def main(
    argv: list[str] | None = None,
) -> int: ...  # python -m claims.seed_reference [path] [--force]
```

- Used by tests with an in-memory connection and by `main` for the persistent file.
- `main` refuses to touch an existing file without `--force` (exit 1).

## Comparison (`src/claims/compare.py`)

```python
def same_text(a: str | None, b: str | None) -> bool: ...
def same_number(a: float | None, b: float | None, tolerance: float = 0.01) -> bool: ...
def same_date(a: str | None, b: str | None) -> bool: ...
def same_bool(a: bool | None, b: int | bool | None) -> bool: ...
```

- Pure functions, no I/O. Rules in research.md section 6.

## Validation Agent (`src/claims/agents/validation_agent.py`)

```python
def run_validation(response: IntakeResponse, conn: sqlite3.Connection) -> ValidationResponse: ...
```

- Calls `check_schema(conn)` first; a `ReferenceDbError` propagates before any claim is processed.
- For each `ClaimRecord`: builds the patient, provider and policy `SectionResult` using the lookups and rules in data-model.md.
- No LLM call, no writes, no logging of claim values. Never raises for a single bad claim.

## Report Agent (`src/claims/agents/report_agent.py`)

```python
def build_report(
    intake: IntakeResponse,
    validation: ValidationResponse,
    *,
    claims_folder: str,
    reference_database: str,
    now: Callable[[], datetime] = datetime.now,
) -> ValidationReport: ...


def save_report(
    report: ValidationReport, reports_folder: Path, now: Callable[[], datetime] = datetime.now
) -> Path: ...


def run_report(
    intake: IntakeResponse,
    validation: ValidationResponse,
    *,
    claims_folder: str,
    reference_database: str,
    reports_folder: Path,
    write: Callable[[str], None] = print,
    now: Callable[[], datetime] = datetime.now,
) -> tuple[ValidationReport, Path, str]: ...
```

- `build_report` merges feature 001 problems and reference results into `valid_fields` and `invalid_fields` (research.md section 8) and computes totals.
- `save_report` creates the folder if needed, writes `validation-report-YYYYMMDD-HHMMSS.json` (adds `-1`, `-2` on a name clash) and returns the path.
- `run_report` builds, saves, prints the console summary through `write` and returns the report, the path and the printed text.

## Graph (`src/claims/validation_graph.py`)

```python
def build_validation_graph(
    extract: Extractor,
    conn: sqlite3.Connection,
    reports_folder: Path,
    reference_database: str,
    write: Callable[[str], None] = print,
): ...
```

- State: `folder`, `intake_response`, `validation_response`, `report`, `report_path`, `printed`.
- Nodes `intake` (feature 001 `run_intake`), `validate` (`run_validation`), `report` (`run_report`). Edges `START -> intake -> validate -> report -> END`.
- Invoked with `{"folder": "<path>"}`.

## Reused from feature 001 (unchanged)

`run_intake`, `build_extractor`, `ClaimRecord`, `IntakeResponse`, `load_settings`, `load_input_folder`.
