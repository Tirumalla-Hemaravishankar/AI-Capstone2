"""Tests for the Validation Agent against an in-memory seeded database."""

import sqlite3

import pytest

from claims.agents.validation_agent import run_validation
from claims.models import (
    Address,
    ClaimRecord,
    IntakeInfo,
    IntakeResponse,
    Patient,
    Policy,
    Provider,
)
from claims.reference_db import ReferenceDbError, connect
from claims.seed_reference import create_schema, seed_demo_data
from claims.validation import invalid_record
from claims.validation_models import SectionResult


@pytest.fixture
def conn() -> sqlite3.Connection:
    connection = connect(":memory:")
    create_schema(connection)
    seed_demo_data(connection)
    return connection


def make_claim(**overrides) -> ClaimRecord:
    """A claim that matches the seeded rows for PAT-10492, PRV-5555 and POL-IND-000001."""
    patient = Patient(
        patient_id="PAT-10492",
        name="Ananya Rao",
        date_of_birth="1992-04-22",
        gender="F",
        policy=Policy(
            policy_number="POL-IND-000001",
            plan_name="Comprehensive Care Plus",
            insurer_name="StarShield Health",
            settlement_mode="reimbursement",
            deductible_remaining=1500.0,
            copay_percentage=10.0,
        ),
    )
    provider = Provider(
        provider_id="PRV-5555",
        name="Apex Diagnostic & Specialty Clinic",
        npi_or_reg_id="REG-TS-55412",
        specialty="Internal Medicine",
        in_network=True,
        address=Address(
            street="14 Jubilee Hills Road",
            city="Hyderabad",
            state="Telangana",
            postal_code="500033",
            country="IN",
        ),
    )
    values = {
        "intake": IntakeInfo(source_file="c.md", status="valid"),
        "claim_id": "CLM-1",
        "service_date_start": "2026-03-15",
        "patient": patient,
        "provider": provider,
    }
    values.update(overrides)
    return ClaimRecord(**values)


def validate(conn: sqlite3.Connection, claim: ClaimRecord) -> dict[str, SectionResult]:
    response = IntakeResponse(folder="f", claims=[claim])
    result = run_validation(response, conn)
    return {section.section: section for section in result.claims[0].sections}


def field(section: SectionResult, name: str):
    return next(item for item in section.fields if item.field == name)


def test_fully_matching_claim_is_valid(conn: sqlite3.Connection) -> None:
    sections = validate(conn, make_claim())
    for section in sections.values():
        assert section.status == "valid"
        assert section.fields
        assert all(item.status == "valid" for item in section.fields)


def test_unknown_patient(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.patient.patient_id = "PAT-NONE"
    section = validate(conn, claim)["patient"]
    assert section.status == "invalid"
    assert section.reason == "patient not found"
    assert all(item.status == "not_checked" for item in section.fields)


def test_date_of_birth_off_by_one_day(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.patient.date_of_birth = "1992-04-23"
    section = validate(conn, claim)["patient"]
    dob = field(section, "patient.date_of_birth")
    assert dob.status == "invalid"
    assert dob.claim_value == "1992-04-23"
    assert dob.reference_value == "1992-04-22"
    assert field(section, "patient.name").status == "valid"
    assert field(section, "patient.gender").status == "valid"


def test_unknown_provider(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.provider.provider_id = "PRV-NONE"
    section = validate(conn, claim)["provider"]
    assert section.reason == "provider not found"


def test_provider_found_by_npi_when_no_provider_id(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.provider.provider_id = None
    section = validate(conn, claim)["provider"]
    assert section.lookup_key == "npi_or_reg_id"
    assert section.status == "valid"


def test_policy_of_different_patient(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.patient.policy.policy_number = "POL-IND-000002"
    section = validate(conn, claim)["policy"]
    owner = field(section, "policy.patient_id")
    assert owner.status == "invalid"
    assert owner.reason == "policy belongs to a different patient"
    assert field(section, "patient.policy.plan_name").status == "invalid"


def test_service_date_outside_coverage(conn: sqlite3.Connection) -> None:
    claim = make_claim(service_date_start="2027-02-01")
    coverage = field(validate(conn, claim)["policy"], "policy.coverage")
    assert coverage.status == "invalid"
    assert coverage.reason == "service date outside coverage period"


def test_null_coverage_end_is_open_ended(conn: sqlite3.Connection) -> None:
    claim = make_claim(service_date_start="2030-01-01")
    claim.patient = Patient(
        patient_id="PAT-30002",
        name="Sara Khan",
        date_of_birth="1978-01-30",
        gender="F",
        policy=Policy(policy_number="POL-IND-000003"),
    )
    coverage = field(validate(conn, claim)["policy"], "policy.coverage")
    assert coverage.status == "valid"


def test_empty_claim_field_is_not_provided(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.patient.gender = None
    section = validate(conn, claim)["patient"]
    assert field(section, "patient.gender").status == "not_provided"
    assert section.status == "valid"


@pytest.mark.parametrize(
    ("section_name", "patch"),
    [
        ("patient", lambda c: setattr(c.patient, "patient_id", None)),
        (
            "provider",
            lambda c: (
                setattr(c.provider, "provider_id", None),
                setattr(c.provider, "npi_or_reg_id", None),
            ),
        ),
        ("policy", lambda c: setattr(c.patient.policy, "policy_number", None)),
    ],
)
def test_missing_identifier(conn: sqlite3.Connection, section_name: str, patch) -> None:
    claim = make_claim()
    patch(claim)
    section = validate(conn, claim)[section_name]
    assert section.reason == "identifier missing"
    assert section.status == "invalid"


def test_duplicate_provider_rows(conn: sqlite3.Connection) -> None:
    conn.execute(
        'INSERT INTO "providerDetails" (provider_id, name, npi_or_reg_id) VALUES (?, ?, ?)',
        ("PRV-DUP", "Dup", "REG-TS-55412"),
    )
    claim = make_claim()
    claim.provider.provider_id = None
    section = validate(conn, claim)["provider"]
    assert section.reason == "duplicate reference records"


def test_no_value_on_file(conn: sqlite3.Connection) -> None:
    conn.execute('UPDATE "patientDetails" SET gender = NULL WHERE patient_id = "PAT-10492"')
    section = validate(conn, make_claim())["patient"]
    gender = field(section, "patient.gender")
    assert gender.status == "invalid"
    assert gender.reason == "no value on file"


def test_invalid_record_gives_three_identifier_missing_sections(
    conn: sqlite3.Connection,
) -> None:
    sections = validate(conn, invalid_record("bad.md", "file is empty"))
    assert len(sections) == 3
    assert all(section.reason == "identifier missing" for section in sections.values())


def test_missing_table_raises_before_processing(conn: sqlite3.Connection) -> None:
    conn.execute('DROP TABLE "providerDetails"')
    with pytest.raises(ReferenceDbError):
        run_validation(IntakeResponse(folder="f", claims=[make_claim()]), conn)


def test_address_and_network_comparison(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.provider.address.city = "  hyderabad "
    claim.provider.in_network = False
    section = validate(conn, claim)["provider"]
    assert field(section, "provider.address.city").status == "valid"
    network = field(section, "provider.in_network")
    assert network.status == "invalid"
    assert network.reference_value is True


def test_deductible_tolerance(conn: sqlite3.Connection) -> None:
    claim = make_claim()
    claim.patient.policy.deductible_remaining = 1500.005
    section = validate(conn, claim)["policy"]
    assert field(section, "patient.policy.deductible_remaining").status == "valid"
