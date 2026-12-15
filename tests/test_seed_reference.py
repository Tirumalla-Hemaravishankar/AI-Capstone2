"""Tests for the reference database seed script."""

import sqlite3
from pathlib import Path

from claims.reference_db import COLUMNS
from claims.seed_reference import create_schema, main, seed_demo_data


def test_create_schema_makes_three_tables_with_columns() -> None:
    conn = sqlite3.connect(":memory:")
    create_schema(conn)
    for table, columns in COLUMNS.items():
        found = [row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')]
        assert found == list(columns)


def test_seed_demo_data_inserts_rows() -> None:
    conn = sqlite3.connect(":memory:")
    create_schema(conn)
    seed_demo_data(conn)
    for table in COLUMNS:
        assert conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] > 0


def test_main_creates_new_file(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "ref.db"
    assert main([str(path)]) == 0
    assert path.is_file()


def test_main_refuses_existing_file_without_force(tmp_path: Path) -> None:
    path = tmp_path / "ref.db"
    path.write_text("keep me", encoding="utf-8")
    assert main([str(path)]) == 1
    assert path.read_text(encoding="utf-8") == "keep me"


def test_main_force_overwrites(tmp_path: Path) -> None:
    path = tmp_path / "ref.db"
    path.write_text("old", encoding="utf-8")
    assert main([str(path), "--force"]) == 0
    conn = sqlite3.connect(path)
    assert conn.execute('SELECT COUNT(*) FROM "patientDetails"').fetchone()[0] > 0
    conn.close()


def test_sample_claim_rows_are_seeded_by_main(tmp_path: Path) -> None:
    path = tmp_path / "ref.db"
    assert main([str(path)]) == 0
    conn = sqlite3.connect(path)
    providers = conn.execute('SELECT 1 FROM "providerDetails" WHERE provider_id = "PRV-3091"')
    policies = conn.execute('SELECT 1 FROM "policyDetails" WHERE policy_number = "POL-IND-773910"')
    assert providers.fetchone() and policies.fetchone()
    conn.close()
