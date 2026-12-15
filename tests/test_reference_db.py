"""Tests for reference database access."""

import sqlite3
from pathlib import Path

import pytest

from claims.reference_db import (
    ReferenceDbError,
    check_schema,
    connect,
    find_patient,
    find_policy,
    find_provider,
)
from claims.seed_reference import create_schema, seed_demo_data


@pytest.fixture
def conn() -> sqlite3.Connection:
    connection = connect(":memory:")
    create_schema(connection)
    seed_demo_data(connection)
    return connection


def test_check_schema_passes(conn: sqlite3.Connection) -> None:
    check_schema(conn)


def test_check_schema_names_missing_table(conn: sqlite3.Connection) -> None:
    conn.execute('DROP TABLE "policyDetails"')
    with pytest.raises(ReferenceDbError, match="policyDetails"):
        check_schema(conn)


def test_check_schema_names_missing_column() -> None:
    conn = connect(":memory:")
    create_schema(conn)
    conn.execute('ALTER TABLE "patientDetails" DROP COLUMN gender')
    with pytest.raises(ReferenceDbError, match="patientDetails.gender"):
        check_schema(conn)


def test_find_patient(conn: sqlite3.Connection) -> None:
    assert len(find_patient(conn, "PAT-10492")) == 1
    assert find_patient(conn, "PAT-NONE") == []


def test_find_provider_by_id_and_by_npi(conn: sqlite3.Connection) -> None:
    assert len(find_provider(conn, "PRV-5555", None)) == 1
    assert len(find_provider(conn, None, "REG-TS-55412")) == 1
    assert find_provider(conn, None, None) == []


def test_find_provider_duplicate_npi(conn: sqlite3.Connection) -> None:
    conn.execute(
        'INSERT INTO "providerDetails" (provider_id, name, npi_or_reg_id) VALUES (?, ?, ?)',
        ("PRV-DUP", "Dup", "REG-TS-55412"),
    )
    assert len(find_provider(conn, None, "REG-TS-55412")) == 2


def test_find_policy(conn: sqlite3.Connection) -> None:
    assert len(find_policy(conn, "POL-IND-000001")) == 1


def test_lookup_is_parameterized(conn: sqlite3.Connection) -> None:
    assert find_patient(conn, "x' OR '1'='1") == []
    assert find_policy(conn, "x' OR '1'='1") == []


def test_connect_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "missing.db"
    with pytest.raises(ReferenceDbError, match="reference database not found: "):
        connect(path)


def test_file_database_is_read_only(tmp_path: Path) -> None:
    path = tmp_path / "ref.db"
    writer = sqlite3.connect(path)
    create_schema(writer)
    writer.commit()
    writer.close()
    conn = connect(path)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute('INSERT INTO "patientDetails" (patient_id, name) VALUES ("a", "b")')
    conn.close()
