"""Tests for the Output Agent using hand-built intake responses."""

import json

from claims.agents.output_agent import run_output
from claims.models import ClaimRecord, IntakeInfo, IntakeResponse, LineItem, Patient


def valid_claim(name: str) -> ClaimRecord:
    return ClaimRecord(
        intake=IntakeInfo(source_file=name, status="valid"),
        claim_id="CLM-1",
        patient=Patient(patient_id="PAT-1", name="Zoë Example"),
        line_items=[LineItem(line_number=1, service_code="99213", total_charge=150.0)],
    )


def response_with(*claims: ClaimRecord) -> IntakeResponse:
    valid = sum(1 for c in claims if c.intake.status == "valid")
    return IntakeResponse(
        folder="x",
        claims=list(claims),
        files_read=len(claims),
        valid_count=valid,
        invalid_count=len(claims) - valid,
    )


def test_two_valid_claims() -> None:
    lines: list[str] = []
    text = run_output(response_with(valid_claim("a.md"), valid_claim("b.md")), lines.append)
    assert "=== a.md (valid) ===" in text
    assert "=== b.md (valid) ===" in text
    assert '  "claim_id": "CLM-1"' in text
    assert text.rstrip().endswith("Summary: 2 files, 2 valid, 0 invalid")


def test_json_is_nested_with_intake_first_and_nulls() -> None:
    text = run_output(response_with(valid_claim("a.md")), lambda _: None)
    body = text.split("===\n", 1)[1].rsplit("\n\nSummary:", 1)[0]
    data = json.loads(body)
    assert next(iter(data)) == "intake"
    assert data["intake"] == {"source_file": "a.md", "status": "valid", "problems": []}
    assert data["status"] is None
    assert data["line_items"][0]["adjudication"] is None
    assert data["totals"]["total_allowed"] is None
    assert '"adjudication": null' in text
    assert "Zoë Example" in text


def test_invalid_claim_shows_problems() -> None:
    bad = ClaimRecord(
        intake=IntakeInfo(
            source_file="bad.md", status="invalid", problems=["patient.patient_id: missing"]
        )
    )
    text = run_output(response_with(valid_claim("a.md"), bad), lambda _: None)
    assert "=== bad.md (invalid) ===" in text
    assert "patient.patient_id: missing" in text
    assert "Summary: 2 files, 1 valid, 1 invalid" in text


def test_empty_response() -> None:
    text = run_output(response_with(), lambda _: None)
    assert text.strip() == "Summary: 0 files, 0 valid, 0 invalid"


def test_returns_what_it_writes() -> None:
    written: list[str] = []
    text = run_output(response_with(valid_claim("a.md")), written.append)
    assert written == [text]
