"""LangGraph pipeline: intake -> validate -> report.

LangGraph is imported only here; the agents are plain Python functions.
"""

import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from claims.agents.intake_agent import Extractor, run_intake
from claims.agents.report_agent import run_report
from claims.agents.validation_agent import run_validation
from claims.models import IntakeResponse
from claims.validation_models import ValidationReport, ValidationResponse


class ValidationState(TypedDict, total=False):
    """Shared graph state passed between the agents."""

    folder: str
    intake_response: IntakeResponse
    validation_response: ValidationResponse
    report: ValidationReport
    report_path: str
    printed: str


def build_validation_graph(
    extract: Extractor,
    conn: sqlite3.Connection,
    reports_folder: Path,
    reference_database: str,
    write: Callable[[str], None] = print,
):
    """Compile the graph START -> intake -> validate -> report -> END."""

    def intake_node(state: ValidationState) -> ValidationState:
        return {"intake_response": run_intake(Path(state["folder"]), extract)}

    def validate_node(state: ValidationState) -> ValidationState:
        return {"validation_response": run_validation(state["intake_response"], conn)}

    def report_node(state: ValidationState) -> ValidationState:
        report, path, text = run_report(
            state["intake_response"],
            state["validation_response"],
            claims_folder=state["folder"],
            reference_database=reference_database,
            reports_folder=reports_folder,
            write=write,
        )
        return {"report": report, "report_path": str(path), "printed": text}

    graph = StateGraph(ValidationState)
    graph.add_node("intake", intake_node)
    graph.add_node("validate", validate_node)
    graph.add_node("report", report_node)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "validate")
    graph.add_edge("validate", "report")
    graph.add_edge("report", END)
    return graph.compile()
