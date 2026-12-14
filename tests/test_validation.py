"""Tests for nested claim validation (spec Field Validation Rules table)."""

from datetime import date

import pytest

from claims.models import (
    ClaimExtraction,
    ExtractedAddress,
    ExtractedDiagnosis,
    ExtractedLineItem,
    ExtractedPatient,
    ExtractedPolicy,
    ExtractedProvider,
)
from claims.validation import invalid_record, validate_extraction

TODAY = date(2026, 12, 14)
ID_RULE = "only letters, digits and hyphens, up to 30 characters"


def make_extraction() -> ClaimExtraction:
    """A complete synthetic claim modelled on the spec example."""
    return ClaimExtraction(
        claim_id="CLM-2026-00001",
        claim_type="outpatient",
        submitted_date="2026-11-18",
        service_date_start="2026-11-15",
        service_date_end="2026-11-15",
        currency="INR",
        patient=ExtractedPatient(
            patient_id="PAT-10492",
            name="Test Patient",
            date_of_birth="1992-04-22",
            gender="F",
            policy=ExtractedPolicy(
                policy_number="POL-TEST-000001",
                plan_name="Sample Care Plan",
                insurer_name="Sample Health Insurer",
                settlement_mode="reimbursement",
                deductible_remaining="1500.00",
                copay_percentage="10",
            ),
        ),
        provider=ExtractedProvider(
            provider_id="PRV-5555",
            name="Sample Specialty Clinic",
            npi_or_reg_id="REG-TS-55412",
            specialty="Internal Medicine",
            in_network="true",
            address=ExtractedAddress(
                street="1 Test Road",
                city="Sample City",
                state="Sample State",
                postal_code="500033",
                country="IN",
            ),
        ),
        diagnoses=[
            ExtractedDiagnosis(sequence="1", code_system="ICD-10", code="J06.9"),
            ExtractedDiagnosis(sequence="2", code_system="ICD-10", code="R50.9"),
        ],
        line_items=[
            ExtractedLineItem(
                line_number="1",
                service_code_system="CPT",
                service_code="99213",
                quantity="1",
                unit_charge="1200.00",
                total_charge="1200.00",
                diagnosis_pointers=["1", "2"],
            ),
            ExtractedLineItem(
                line_number="2",
                service_code_system="CPT",
                service_code="87880",
                quantity="1",
                unit_charge="950.00",
                total_charge="950.00",
                diagnosis_pointers=["1"],
            ),
        ],
        total_billed="2150.00",
    )


def check(extraction: ClaimExtraction):
    return validate_extraction(extraction, "claim.md", today=TODAY)


def problems_after(change) -> list[str]:
    """Apply `change` to a fresh complete extraction and return the problems."""
    extraction = make_extraction()
    change(extraction)
    return check(extraction).intake.problems


# Complete claim


def test_complete_claim_is_valid() -> None:
    record = check(make_extraction())
    assert record.intake.status == "valid"
    assert record.intake.problems == []
    assert record.intake.source_file == "claim.md"


def test_adjudication_and_payment_fields_are_null() -> None:
    record = check(make_extraction())
    assert record.status is None
    assert all(line.adjudication is None for line in record.line_items)
    assert record.totals.total_billed == 2150.0
    assert record.totals.total_allowed is None
    assert record.totals.total_plan_paid is None
    assert record.totals.total_patient_responsibility is None


# Required fields


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda e: setattr(e, "claim_id", None), "claim_id: missing"),
        (lambda e: setattr(e, "service_date_start", None), "service_date_start: missing"),
        (lambda e: setattr(e, "currency", None), "currency: missing"),
        (lambda e: setattr(e.patient, "patient_id", None), "patient.patient_id: missing"),
        (lambda e: setattr(e, "patient", None), "patient.patient_id: missing"),
        (lambda e: setattr(e.provider, "npi_or_reg_id", None), "provider.npi_or_reg_id: missing"),
        (lambda e: setattr(e, "line_items", []), "line_items: missing"),
        (
            lambda e: setattr(e.line_items[0], "service_code", None),
            "line_items[1].service_code: missing",
        ),
        (
            lambda e: setattr(e.line_items[0], "total_charge", None),
            "line_items[1].total_charge: missing",
        ),
        (lambda e: setattr(e, "total_billed", None), "totals.total_billed: missing"),
    ],
)
def test_required_field_missing(change, problem: str) -> None:
    assert problem in problems_after(change)


# One failing value per rule


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda e: setattr(e, "claim_id", "CLM 1"), f"claim_id: {ID_RULE}"),
        (
            lambda e: setattr(e, "currency", "RUPEE"),
            "currency: must be a three-letter ISO 4217 code",
        ),
        (
            lambda e: setattr(e, "submitted_date", "2026-11-14"),
            "submitted_date: before service_date_start",
        ),
        (
            lambda e: setattr(e, "service_date_end", "2026-11-14"),
            "service_date_end: before service_date_start",
        ),
        (
            lambda e: setattr(e, "service_date_start", "2026-12-15"),
            "service_date_start: in the future",
        ),
        (
            lambda e: setattr(e.patient, "date_of_birth", "2026-11-16"),
            "patient.date_of_birth: after service_date_start",
        ),
        (
            lambda e: setattr(e.patient, "name", "12345"),
            "patient.name: only letters, spaces, hyphens, apostrophes and periods, "
            "with at least one letter",
        ),
        (
            lambda e: setattr(e.patient.policy, "policy_number", "POL#1"),
            f"patient.policy.policy_number: {ID_RULE}",
        ),
        (
            lambda e: setattr(e.patient.policy, "copay_percentage", "150"),
            "patient.policy.copay_percentage: must be a number from 0 to 100",
        ),
        (
            lambda e: setattr(e.patient.policy, "deductible_remaining", "-1"),
            "patient.policy.deductible_remaining: must be a number zero or greater",
        ),
        (
            lambda e: setattr(e.provider, "npi_or_reg_id", "12345"),
            "provider.npi_or_reg_id: an all-digit ID must be a 10-digit NPI",
        ),
        (
            lambda e: setattr(e.provider, "name", "12345"),
            "provider.name: must contain a letter",
        ),
        (
            lambda e: setattr(e.provider, "in_network", "maybe"),
            "provider.in_network: must be true or false",
        ),
        (
            lambda e: setattr(e.provider.address, "country", "IND"),
            "provider.address.country: must be a two-letter ISO 3166 code",
        ),
        (
            lambda e: setattr(e.diagnoses[0], "code", "12345"),
            "diagnoses[1].code: 12345 is not a valid ICD-10 code",
        ),
        (
            lambda e: setattr(e.line_items[0], "service_code", "9921"),
            "line_items[1].service_code: 9921 is not a valid CPT code",
        ),
        (
            lambda e: setattr(e.line_items[0], "quantity", "0"),
            "line_items[1].quantity: must be a whole number greater than zero",
        ),
        (
            lambda e: setattr(e.line_items[0], "total_charge", "0"),
            "line_items[1].total_charge: must be greater than zero",
        ),
        (
            lambda e: setattr(e.line_items[1], "diagnosis_pointers", ["3"]),
            "line_items[2].diagnosis_pointers: 3 does not match a diagnosis sequence",
        ),
    ],
)
def test_rule_break(change, problem: str) -> None:
    assert problem in problems_after(change)


@pytest.mark.parametrize("value", ["REG-TS-55412", "1003000126"])
def test_provider_ids_that_pass(value: str) -> None:
    assert problems_after(lambda e: setattr(e.provider, "npi_or_reg_id", value)) == []


def test_other_code_system_is_not_format_checked() -> None:
    def change(e: ClaimExtraction) -> None:
        e.line_items[0].service_code_system = "OTHER"
        e.line_items[0].service_code = "ABC.123"

    assert problems_after(change) == []


# Money checks


def test_line_total_must_match_quantity_times_unit_charge() -> None:
    def change(e: ClaimExtraction) -> None:
        e.line_items[0].quantity = "2"

    assert (
        "line_items[1].total_charge: 1200.00 does not equal quantity x unit_charge 2400.00"
        in problems_after(change)
    )


def test_total_billed_must_match_sum_of_lines() -> None:
    assert (
        "totals.total_billed: 2100.00 does not equal sum of line totals 2150.00"
        in problems_after(lambda e: setattr(e, "total_billed", "2100.00"))
    )


def test_rounding_difference_within_one_cent_passes() -> None:
    assert problems_after(lambda e: setattr(e, "total_billed", "2150.01")) == []


def test_line_check_skipped_without_quantity() -> None:
    def change(e: ClaimExtraction) -> None:
        e.line_items[0].quantity = None
        e.line_items[0].unit_charge = "5000"

    assert problems_after(change) == []


# Normalization


def test_values_are_normalized() -> None:
    extraction = make_extraction()
    extraction.submitted_date = "11/18/2026"
    extraction.currency = "inr"
    extraction.provider.address.country = "in"
    extraction.provider.in_network = "Yes"
    extraction.diagnoses[0].code = "j06.9"
    record = check(extraction)
    assert record.intake.problems == []
    assert record.submitted_date == "2026-11-18"
    assert record.currency == "INR"
    assert record.provider.address.country == "IN"
    assert record.provider.in_network is True
    assert record.diagnoses[0].code == "J06.9"
    assert record.line_items[0].diagnosis_pointers == [1, 2]
    assert record.patient.policy.copay_percentage == 10.0


def test_missing_numbering_and_diagnosis_code_system_are_filled() -> None:
    extraction = make_extraction()
    for item in extraction.diagnoses:
        item.sequence = None
        item.code_system = None
    for item in extraction.line_items:
        item.line_number = None
    record = check(extraction)
    assert record.intake.problems == []
    assert [d.sequence for d in record.diagnoses] == [1, 2]
    assert [d.code_system for d in record.diagnoses] == ["ICD-10", "ICD-10"]
    assert [line.line_number for line in record.line_items] == [1, 2]


@pytest.mark.parametrize(("code", "system"), [("J1100", "HCPCS"), ("99213", "CPT")])
def test_missing_service_code_system_is_inferred(code: str, system: str) -> None:
    extraction = make_extraction()
    extraction.line_items[0].service_code_system = None
    extraction.line_items[0].service_code = code
    record = check(extraction)
    assert record.intake.problems == []
    assert record.line_items[0].service_code_system == system


def test_missing_service_code_system_with_bad_code() -> None:
    def change(e: ClaimExtraction) -> None:
        e.line_items[0].service_code_system = None
        e.line_items[0].service_code = "ABC"

    assert "line_items[1].service_code: ABC is not a valid CPT or HCPCS code" in problems_after(
        change
    )


def test_placeholders_in_optional_fields_keep_claim_valid() -> None:
    extraction = make_extraction()
    extraction.patient.name = "N/A"
    extraction.provider.specialty = "unknown"
    record = check(extraction)
    assert record.intake.status == "valid"
    assert record.patient.name is None
    assert record.provider.specialty is None


def test_all_problems_reported_together_in_schema_order() -> None:
    def change(e: ClaimExtraction) -> None:
        e.claim_id = "BAD ID"
        e.diagnoses[0].code = "12345"
        e.total_billed = "0"

    assert problems_after(change) == [
        f"claim_id: {ID_RULE}",
        "diagnoses[1].code: 12345 is not a valid ICD-10 code",
        "totals.total_billed: must be greater than zero",
    ]


def test_invalid_record_has_only_intake() -> None:
    record = invalid_record("empty.md", "file is empty")
    assert record.intake.status == "invalid"
    assert record.intake.problems == ["file is empty"]
    assert record.claim_id is None
    assert record.patient is None
    assert record.totals.total_billed is None
