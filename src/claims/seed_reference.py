"""Create the reference tables and insert synthetic demo rows.

Usage: `python -m claims.seed_reference [path] [--force]`. The path defaults to the
`reference-db` setting. An existing database file is never overwritten without --force.
All rows are made-up data.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

from claims.config import load_reference_db

SCHEMA = """
CREATE TABLE "patientDetails" (
    patient_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    date_of_birth TEXT,
    gender TEXT
);
CREATE TABLE "providerDetails" (
    provider_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    npi_or_reg_id TEXT,
    specialty TEXT,
    in_network INTEGER,
    street TEXT,
    city TEXT,
    state TEXT,
    postal_code TEXT,
    country TEXT
);
CREATE INDEX idx_provider_npi ON "providerDetails" (npi_or_reg_id);
CREATE TABLE "policyDetails" (
    policy_number TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    plan_name TEXT,
    insurer_name TEXT,
    settlement_mode TEXT,
    deductible_remaining REAL,
    copay_percentage REAL,
    coverage_start TEXT,
    coverage_end TEXT
);
"""

PATIENTS = [
    ("PAT-10492", "Ananya Rao", "1992-04-22", "F"),
    ("PAT-20001", "Rahul Mehta", "1985-09-10", "M"),
    ("PAT-30002", "Sara Khan", "1978-01-30", "F"),
]

PROVIDERS = [
    (
        "PRV-5555",
        "Apex Diagnostic & Specialty Clinic",
        "REG-TS-55412",
        "Internal Medicine",
        1,
        "14 Jubilee Hills Road",
        "Hyderabad",
        "Telangana",
        "500033",
        "IN",
    ),
    (
        "PRV-6666",
        "Lakeview Family Care",
        "REG-KA-77120",
        "General Practice",
        0,
        "22 Lake Road",
        "Bengaluru",
        "Karnataka",
        "560001",
        "IN",
    ),
    (
        "PRV-7777",
        "City Heart Institute",
        "1003000126",
        "Cardiology",
        1,
        "500 Main Street",
        "Springfield",
        "Illinois",
        "62701",
        "US",
    ),
]

POLICIES = [
    (
        "POL-IND-000001",
        "PAT-10492",
        "Comprehensive Care Plus",
        "StarShield Health",
        "reimbursement",
        1500.0,
        10.0,
        "2026-01-01",
        "2026-12-31",
    ),
    (
        "POL-IND-000002",
        "PAT-20001",
        "Basic Shield",
        "StarShield Health",
        "cashless",
        5000.0,
        20.0,
        "2025-01-01",
        "2026-06-30",
    ),
    (
        "POL-IND-000003",
        "PAT-30002",
        "Family Plus",
        "StarShield Health",
        "reimbursement",
        0.0,
        0.0,
        "2026-01-01",
        None,
    ),
]


# Rows that match the sample claim in documents/claims_intake/claims.md (the positive scenario).
# Kept apart from seed_demo_data so the unit tests keep a small, fixed dataset.
SAMPLE_PROVIDERS = [
    (
        "PRV-3091",
        "Apex Diagnostic & Specialty Clinic",
        "REG-TS-55412",
        "Internal Medicine",
        1,
        "14 Jubilee Hills Road",
        "Hyderabad",
        "Telangana",
        "500033",
        "IN",
    ),
]

SAMPLE_POLICIES = [
    (
        "POL-IND-773910",
        "PAT-10492",
        "Comprehensive Care Plus",
        "StarShield Health",
        "reimbursement",
        1500.0,
        10.0,
        "2026-01-01",
        "2026-12-31",
    ),
]


def create_schema(conn: sqlite3.Connection) -> None:
    """Create the three reference tables."""
    conn.executescript(SCHEMA)


def seed_demo_data(conn: sqlite3.Connection) -> None:
    """Insert the synthetic demo rows."""
    conn.executemany('INSERT INTO "patientDetails" VALUES (?, ?, ?, ?)', PATIENTS)
    conn.executemany('INSERT INTO "providerDetails" VALUES (?,?,?,?,?,?,?,?,?,?)', PROVIDERS)
    conn.executemany('INSERT INTO "policyDetails" VALUES (?,?,?,?,?,?,?,?,?)', POLICIES)
    conn.commit()


def seed_sample_claim_data(conn: sqlite3.Connection) -> None:
    """Insert the rows that the sample claims in documents/claims_intake are checked against."""
    conn.executemany('INSERT INTO "providerDetails" VALUES (?,?,?,?,?,?,?,?,?,?)', SAMPLE_PROVIDERS)
    conn.executemany('INSERT INTO "policyDetails" VALUES (?,?,?,?,?,?,?,?,?)', SAMPLE_POLICIES)
    conn.commit()


def main(argv: list[str] | None = None) -> int:
    """Create a demo database file. Returns the exit code."""
    parser = argparse.ArgumentParser(description="Create the synthetic reference database.")
    parser.add_argument("path", nargs="?", help="database file (default: reference-db setting)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing file")
    args = parser.parse_args(argv)
    path = Path(args.path) if args.path else load_reference_db()

    if path.exists() and not args.force:
        print(f"Error: {path} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    try:
        create_schema(conn)
        seed_demo_data(conn)
        seed_sample_claim_data(conn)
    finally:
        conn.close()
    print(f"Created reference database: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
