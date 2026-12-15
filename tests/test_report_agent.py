"""Tests for the Report Agent: building, saving and printing the validation report."""

import json
from datetime import datetime
from pathlib import Path

from claims.agents.report_agent import build_report, run_report, save_report
from claims.models import ClaimRecord, IntakeInfo, IntakeResponse
from claims.validation import invalid_record
from claims.validation_models import (
    ClaimValidation,
    FieldResult,
    SectionResult,
    ValidationResponse,
)

NOW = datetime(2026, 12, 14, 10, 15, 0)


def clock() -> datetime:
    return NOW


def claim(name: str, problems: list[str] | None = None, **extra) -> ClaimRecord:
    status = "invalid" if problems else "valid"
    return ClaimRecord(
        intake=IntakeInfo(source_file=name, status=status, problems=problems or []),
        claim_id=name.removesuffix(".md"),
        **extra,
    )


def section(name: str, fields: list[FieldResult], reason: str | None = None) -> SectionResult:
    bad = reason is not None or any(f.status == "invalid" for f in fields)
    return SectionResult(
        section=name,  # type: ignore[arg-type]
        table=f"{name}Details",
        lookup_key="id",
        lookup_value="X",
        record_found=reason is None,
        status="invalid" if bad else "valid",
        reason=reason,
        fields=fields,
    )


def ok(path: str) -> FieldResult:
    return FieldResult(field=path, status="valid", claim_value="a", reference_value="a")


def bad(path: str) -> FieldResult:
    return FieldResult(
        field=path,
        status="invalid",
        reason="does not match reference",
        claim_value="a",
        reference_value="b",
    )


def validation(name: str, *sections: SectionResult) -> ClaimValidation:
    return ClaimValidation(source_file=name, sections=list(sections))


def build(claims, validations):
    return build_report(
        IntakeResponse(folder="f", claims=claims),
        ValidationResponse(claims=validations),
        claims_folder="f",
        reference_database="db",
        now=clock,
    )


def test_totals_for_three_claims() -> None:
    claims = [claim("a.md"), claim("b.md"), claim("c.md")]
    validations = [
        validation("a.md", section("patient", [ok("patient.name")])),
        validation("b.md", section("patient", [bad("patient.name"), ok("patient.gender")])),
        validation("c.md", section("patient", [ok("patient.name")])),
    ]
    report = build(claims, validations)
    assert report.totals.claims_checked == 3
    assert report.totals.valid_claims == 2
    assert report.totals.invalid_claims == 1
    assert report.totals.invalid_fields == 1
    # 3 reference fields + 3 format fields (claim_id)
    assert report.totals.valid_fields == 6
    assert report.generated_at == "2026-12-14T10:15:00"


def test_reference_invalid_fields_carry_details() -> None:
    sec = section("patient", [bad("patient.name"), bad("patient.gender")])
    report = build([claim("a.md")], [validation("a.md", sec)])
    entry = report.claims[0]
    assert [f.field for f in entry.invalid_fields] == ["patient.name", "patient.gender"]
    first = entry.invalid_fields[0]
    assert first.source == "patientDetails"
    assert first.reason == "does not match reference"
    assert first.claim_value == "a"
    assert first.reference_value == "b"


def test_format_problem_is_split_at_first_colon() -> None:
    problem = "diagnoses[1].code: 12345 is not a valid ICD-10 code"
    report = build([claim("a.md", [problem])], [validation("a.md")])
    item = report.claims[0].invalid_fields[0]
    assert item.field == "diagnoses[1].code"
    assert item.source == "format"
    assert item.reason == "12345 is not a valid ICD-10 code"


def test_valid_format_fields_and_skipped_content() -> None:
    record = claim("a.md", service_date_start="2026-03-15")
    entry = build([record], [validation("a.md")]).claims[0]
    valid = {f.field: f for f in entry.valid_fields}
    assert valid["claim_id"].source == "format"
    assert valid["service_date_start"].claim_value == "2026-03-15"
    assert not any(name.startswith("intake") for name in valid)
    assert "claim_type" not in valid
    assert "totals.total_allowed" not in valid
    assert "diagnoses" not in valid


def test_section_failure_adds_invalid_field() -> None:
    sec = section("patient", [FieldResult(field="patient.name", status="not_checked")])
    sec.reason = "patient not found"
    sec.status = "invalid"
    entry = build([claim("a.md")], [validation("a.md", sec)]).claims[0]
    assert any(
        f.field == "patient" and f.reason == "patient not found" for f in entry.invalid_fields
    )


def test_not_provided_and_not_checked_are_not_counted() -> None:
    sec = section(
        "patient",
        [
            FieldResult(field="patient.gender", status="not_provided"),
            FieldResult(field="patient.name", status="not_checked"),
        ],
    )
    entry = build([claim("a.md")], [validation("a.md", sec)]).claims[0]
    listed = [f.field for f in entry.valid_fields + entry.invalid_fields]
    assert "patient.gender" not in listed
    assert "patient.name" not in listed
    assert len(entry.sections[0].fields) == 2


def test_status_valid_only_when_nothing_invalid() -> None:
    good = build([claim("a.md")], [validation("a.md", section("patient", [ok("patient.name")]))])
    assert good.claims[0].status == "valid"
    flagged = build([claim("a.md", ["x: y"])], [validation("a.md")])
    assert flagged.claims[0].status == "invalid"


def test_invalid_record_is_reported() -> None:
    record = invalid_record("bad.md", "file is empty")
    entry = build([record], [validation("bad.md")]).claims[0]
    assert entry.status == "invalid"
    assert any("file is empty" in (f.reason or "") for f in entry.invalid_fields)


def test_each_field_in_exactly_one_list() -> None:
    sec = section("patient", [ok("patient.name"), bad("patient.gender")])
    entry = build([claim("a.md")], [validation("a.md", sec)]).claims[0]
    valid = {f.field for f in entry.valid_fields}
    invalid = {f.field for f in entry.invalid_fields}
    assert not valid & invalid


def test_save_report_creates_folder_and_file(tmp_path: Path) -> None:
    report = build([claim("a.md")], [validation("a.md")])
    folder = tmp_path / "new" / "reports"
    path = save_report(report, folder, clock)
    assert path == folder / "validation-report-20261214-101500.json"
    assert json.loads(path.read_text(encoding="utf-8")) == report.model_dump(mode="json")


def test_save_report_keeps_non_ascii(tmp_path: Path) -> None:
    report = build([claim("a.md", claim_type="Café")], [validation("a.md")])
    path = save_report(report, tmp_path, clock)
    assert "Café" in path.read_text(encoding="utf-8")


def test_same_second_never_overwrites(tmp_path: Path) -> None:
    report = build([claim("a.md")], [validation("a.md")])
    first = save_report(report, tmp_path, clock)
    before = first.read_text(encoding="utf-8")
    second = save_report(report, tmp_path, clock)
    assert second.name == "validation-report-20261214-101500-1.json"
    assert first.read_text(encoding="utf-8") == before


def run(tmp_path: Path, claims, validations):
    lines: list[str] = []
    result = run_report(
        IntakeResponse(folder="f", claims=claims),
        ValidationResponse(claims=validations),
        claims_folder="f",
        reference_database="db",
        reports_folder=tmp_path,
        write=lines.append,
        now=clock,
    )
    return result, lines


def test_run_report_summary(tmp_path: Path) -> None:
    claims = [claim("a.md"), claim("b.md")]
    validations = [
        validation("a.md", section("patient", [ok("patient.name")])),
        validation("b.md", section("patient", [bad("patient.name")])),
    ]
    (report, path, text), lines = run(tmp_path, claims, validations)
    out = text.splitlines()
    assert out[0] == ("Validated 2 claims: 1 valid, 1 invalid (fields: 3 valid, 1 invalid)")
    assert out[1] == "Invalid claims:"
    assert out[2] == "  b.md: patient.name (does not match reference)"
    assert out[-1] == f"Report saved: {path}"
    assert lines == [text]


def test_invalid_block_omitted_when_all_valid(tmp_path: Path) -> None:
    (_, _, text), _ = run(
        tmp_path, [claim("a.md")], [validation("a.md", section("patient", [ok("patient.name")]))]
    )
    assert "Invalid claims:" not in text


def test_empty_response_still_saves_report(tmp_path: Path) -> None:
    (report, path, text), _ = run(tmp_path, [], [])
    assert text.splitlines()[0] == (
        "Validated 0 claims: 0 valid, 0 invalid (fields: 0 valid, 0 invalid)"
    )
    assert path.is_file()
    assert json.loads(path.read_text(encoding="utf-8"))["claims"] == []
