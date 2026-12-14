"""Tests for the Intake Agent. A fake extractor stands in for the LLM."""

import shutil
from pathlib import Path

import pytest

from claims.agents.intake_agent import run_intake
from claims.models import ClaimExtraction, ExtractedDiagnosis
from tests.factories import complete_extraction

FIXTURES = Path(__file__).parent / "fixtures"

COMPLETE = complete_extraction()
MISSING_PATIENT = complete_extraction(claim_id="CLM-T002", patient_id=None)


def fake_extract(text: str) -> ClaimExtraction:
    """Return a fixed extraction chosen by the claim ID found in the text."""
    if "CLM-T002" in text:
        return MISSING_PATIENT
    return COMPLETE


def failing_extract(text: str) -> ClaimExtraction:
    raise RuntimeError("model unavailable")


def copy_fixtures(dest: Path, *names: str) -> Path:
    for name in names:
        shutil.copy(FIXTURES / name, dest / name)
    return dest


def test_one_complete_file(tmp_path: Path) -> None:
    folder = copy_fixtures(tmp_path, "claim_complete.md")
    response = run_intake(folder, fake_extract)
    assert response.files_read == 1
    assert response.valid_count == 1
    record = response.claims[0]
    assert record.intake.source_file == "claim_complete.md"
    assert record.intake.status == "valid"
    assert record.claim_id == "CLM-T001"


def test_multiple_files_sorted_and_txt_ignored(tmp_path: Path) -> None:
    folder = copy_fixtures(
        tmp_path, "claim_missing_member.md", "claim_complete.md", "claim_empty.md", "notes.txt"
    )
    response = run_intake(folder, fake_extract)
    assert response.files_read == 3
    assert [c.intake.source_file for c in response.claims] == [
        "claim_complete.md",
        "claim_empty.md",
        "claim_missing_member.md",
    ]


def test_missing_patient_is_invalid(tmp_path: Path) -> None:
    folder = copy_fixtures(tmp_path, "claim_missing_member.md")
    record = run_intake(folder, fake_extract).claims[0]
    assert record.intake.status == "invalid"
    assert "patient.patient_id: missing" in record.intake.problems


def test_empty_file_is_invalid_without_calling_extractor(tmp_path: Path) -> None:
    folder = copy_fixtures(tmp_path, "claim_empty.md")
    calls: list[str] = []

    def tracking_extract(text: str) -> ClaimExtraction:
        calls.append(text)
        return COMPLETE

    response = run_intake(folder, tracking_extract)
    assert calls == []
    assert response.claims[0].intake.status == "invalid"
    assert response.invalid_count == 1


def test_extractor_failure_marks_only_that_file(tmp_path: Path) -> None:
    folder = copy_fixtures(tmp_path, "claim_complete.md", "claim_missing_member.md")

    def flaky_extract(text: str) -> ClaimExtraction:
        if "CLM-T001" in text:
            return failing_extract(text)
        return fake_extract(text)

    response = run_intake(folder, flaky_extract)
    assert response.files_read == 2
    failed = response.claims[0]
    assert failed.intake.status == "invalid"
    assert failed.intake.problems == ["extraction failed: RuntimeError"]
    assert response.claims[1].claim_id == "CLM-T002"


def test_empty_folder(tmp_path: Path) -> None:
    response = run_intake(tmp_path, fake_extract)
    assert response.files_read == 0
    assert response.claims == []


def test_missing_folder_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        run_intake(tmp_path / "does_not_exist", fake_extract)


def test_subfolders_and_hidden_files_are_skipped(tmp_path: Path) -> None:
    sub = tmp_path / "nested"
    sub.mkdir()
    copy_fixtures(sub, "claim_complete.md")
    (tmp_path / "~draft.md").write_text("Claim ID: CLM-T001", encoding="utf-8")
    (tmp_path / "UPPER.MD").write_text("Claim ID: CLM-T001", encoding="utf-8")
    response = run_intake(tmp_path, fake_extract)
    assert [c.intake.source_file for c in response.claims] == ["UPPER.MD"]


def test_long_file_is_one_record(tmp_path: Path) -> None:
    folder = copy_fixtures(tmp_path, "claim_long_sections.md")
    received: list[str] = []

    def recording_extract(text: str) -> ClaimExtraction:
        received.append(text)
        return COMPLETE

    response = run_intake(folder, recording_extract)

    full_text = (FIXTURES / "claim_long_sections.md").read_text(encoding="utf-8")
    assert received == [full_text]
    assert response.files_read == 1
    assert [c.intake.source_file for c in response.claims] == ["claim_long_sections.md"]


def test_input_folder_is_not_modified(tmp_path: Path) -> None:
    folder = copy_fixtures(
        tmp_path, "claim_complete.md", "claim_missing_member.md", "claim_long_sections.md"
    )
    before = {path.name: path.read_bytes() for path in folder.iterdir()}

    run_intake(folder, fake_extract)

    after = {path.name: path.read_bytes() for path in folder.iterdir()}
    assert after == before


def test_bad_optional_fields_make_record_invalid(tmp_path: Path) -> None:
    (tmp_path / "claim.md").write_text("synthetic claim", encoding="utf-8")
    bad = complete_extraction()
    bad.diagnoses = [ExtractedDiagnosis(code="12345")]
    bad.patient.date_of_birth = "2026-03-16"

    response = run_intake(tmp_path, lambda text: bad)

    assert response.invalid_count == 1
    problems = response.claims[0].intake.problems
    assert "diagnoses[1].code: 12345 is not a valid ICD-10 code" in problems
    assert "patient.date_of_birth: after service_date_start" in problems
