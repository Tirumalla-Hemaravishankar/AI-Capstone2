"""Access to the reference tables in SQLite (patientDetails, providerDetails, policyDetails).

`connect(":memory:")` gives a private in-memory database (tests). A file path opens the
persistent database read-only, so the application can never change reference data. All
queries are parameterized. Column names are an assumption (data-model.md); they are
listed once, in COLUMNS.
"""

import sqlite3
from pathlib import Path

PATIENT_TABLE = "patientDetails"
PROVIDER_TABLE = "providerDetails"
POLICY_TABLE = "policyDetails"

COLUMNS: dict[str, tuple[str, ...]] = {
    PATIENT_TABLE: ("patient_id", "name", "date_of_birth", "gender"),
    PROVIDER_TABLE: (
        "provider_id",
        "name",
        "npi_or_reg_id",
        "specialty",
        "in_network",
        "street",
        "city",
        "state",
        "postal_code",
        "country",
    ),
    POLICY_TABLE: (
        "policy_number",
        "patient_id",
        "plan_name",
        "insurer_name",
        "settlement_mode",
        "deductible_remaining",
        "copay_percentage",
        "coverage_start",
        "coverage_end",
    ),
}


class ReferenceDbError(Exception):
    """Raised when the reference database or one of its tables cannot be used."""


def connect(path: str | Path = ":memory:", *, read_only: bool = True) -> sqlite3.Connection:
    """Open the reference database. Rows can be read by column name."""
    if str(path) == ":memory:":
        conn = sqlite3.connect(":memory:")
    else:
        file = Path(path)
        if not file.is_file():
            raise ReferenceDbError(f"reference database not found: {file}")
        mode = "ro" if read_only else "rw"
        try:
            conn = sqlite3.connect(f"{file.resolve().as_uri()}?mode={mode}", uri=True)
        except sqlite3.Error as exc:
            raise ReferenceDbError(f"reference database cannot be opened: {file}") from exc
    conn.row_factory = sqlite3.Row
    return conn


def check_schema(conn: sqlite3.Connection) -> None:
    """Raise ReferenceDbError naming the first missing table or column."""
    for table, expected in COLUMNS.items():
        rows = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        if not rows:
            raise ReferenceDbError(f"reference database is missing table or column: {table}")
        present = {row["name"] for row in rows}
        for column in expected:
            if column not in present:
                raise ReferenceDbError(
                    f"reference database is missing table or column: {table}.{column}"
                )


def find_patient(conn: sqlite3.Connection, patient_id: str) -> list[sqlite3.Row]:
    """Return the patientDetails rows for `patient_id` (empty list when not found)."""
    sql = f'SELECT * FROM "{PATIENT_TABLE}" WHERE patient_id = ?'
    return conn.execute(sql, (patient_id,)).fetchall()


def find_provider(
    conn: sqlite3.Connection, provider_id: str | None, npi_or_reg_id: str | None
) -> list[sqlite3.Row]:
    """Return providerDetails rows by `provider_id`, else by `npi_or_reg_id`."""
    if provider_id:
        sql = f'SELECT * FROM "{PROVIDER_TABLE}" WHERE provider_id = ?'
        return conn.execute(sql, (provider_id,)).fetchall()
    if npi_or_reg_id:
        sql = f'SELECT * FROM "{PROVIDER_TABLE}" WHERE npi_or_reg_id = ?'
        return conn.execute(sql, (npi_or_reg_id,)).fetchall()
    return []


def find_policy(conn: sqlite3.Connection, policy_number: str) -> list[sqlite3.Row]:
    """Return the policyDetails rows for `policy_number` (empty list when not found)."""
    sql = f'SELECT * FROM "{POLICY_TABLE}" WHERE policy_number = ?'
    return conn.execute(sql, (policy_number,)).fetchall()
