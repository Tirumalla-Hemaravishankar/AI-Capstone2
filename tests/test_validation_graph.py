"""Tests for the validation graph with a fake extractor and an in-memory database."""

import shutil
from pathlib import Path

from claims.reference_db import connect
from claims.seed_reference import create_schema, seed_demo_data
from claims.validation_graph import build_validation_graph
from tests.factories import complete_extraction

FIXTURES = Path(__file__).parent / "fixtures"


def test_graph_runs_end_to_end(tmp_path: Path) -> None:
    folder = tmp_path / "claims"
    folder.mkdir()
    shutil.copy(FIXTURES / "claim_complete.md", folder / "claim_complete.md")
    conn = connect(":memory:")
    create_schema(conn)
    seed_demo_data(conn)
    lines: list[str] = []
    graph = build_validation_graph(
        lambda text: complete_extraction(), conn, tmp_path / "reports", "memory", lines.append
    )
    state = graph.invoke({"folder": str(folder)})
    assert state["intake_response"].files_read == 1
    assert len(state["validation_response"].claims) == 1
    assert state["report"].totals.claims_checked == 1
    assert Path(state["report_path"]).is_file()
    assert "Validated 1 claims" in state["printed"]
    assert lines == [state["printed"]]
