"""Tests for the LangGraph wiring between the Intake and Output agents."""

import shutil
from pathlib import Path

from claims.graph import build_graph
from claims.models import ClaimExtraction
from tests.factories import complete_extraction

FIXTURES = Path(__file__).parent / "fixtures"


def fake_extract(text: str) -> ClaimExtraction:
    patient_id = "PAT-T001" if "Member ID" in text else None
    return complete_extraction(patient_id=patient_id)


def test_graph_runs_intake_then_output(tmp_path: Path) -> None:
    for name in ("claim_complete.md", "claim_missing_member.md"):
        shutil.copy(FIXTURES / name, tmp_path / name)
    written: list[str] = []
    graph = build_graph(fake_extract, written.append)

    state = graph.invoke({"folder": str(tmp_path)})

    response = state["intake_response"]
    assert response.files_read == 2
    assert response.valid_count == 1
    assert response.invalid_count == 1
    assert "Summary: 2 files, 1 valid, 1 invalid" in state["printed"]
    assert written == [state["printed"]]
