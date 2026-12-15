"""Report Agent: builds, saves and prints the validation report.

Merges the feature 001 format problems with the reference-table results into one JSON
report. The saved file holds claim and reference values; the console summary prints only
field paths and reasons. Plain Python, no LLM.
"""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from claims.models import ClaimRecord, IntakeResponse
from claims.validation_models import (
    ClaimReportEntry,
    ClaimValidation,
    ReportField,
    ReportTotals,
    ValidationReport,
    ValidationResponse,
)

# Parts of the claim record that are not checked by format (intake block, later agents' fields).
SKIPPED_KEYS = {"intake", "status", "adjudication", "total_allowed", "total_plan_paid"}
SKIPPED_KEYS |= {"total_patient_responsibility"}


def _leaves(value: Any, path: str = "") -> list[tuple[str, Any]]:
    """Return (path, value) for every present scalar in a dumped claim record."""
    if isinstance(value, dict):
        found: list[tuple[str, Any]] = []
        for key, item in value.items():
            if key in SKIPPED_KEYS:
                continue
            found += _leaves(item, f"{path}.{key}" if path else key)
        return found
    if isinstance(value, list):
        if value and all(not isinstance(item, dict | list) for item in value):
            return [(path, ", ".join(str(item) for item in value))]
        found = []
        for index, item in enumerate(value, start=1):
            found += _leaves(item, f"{path}[{index}]")
        return found
    return [] if value is None else [(path, value)]


def _split_problem(problem: str) -> tuple[str, str]:
    """Split a feature 001 problem `<field path>: <reason>` into its two parts."""
    if ": " in problem:
        field, reason = problem.split(": ", 1)
        return field, reason
    return "claim_file", problem


def _format_fields(claim: ClaimRecord) -> tuple[list[ReportField], list[ReportField]]:
    """Return (valid, invalid) format fields for one claim."""
    invalid = []
    for problem in claim.intake.problems:
        field, reason = _split_problem(problem)
        invalid.append(ReportField(field=field, source="format", reason=reason))
    failing = {item.field for item in invalid}
    valid = [
        ReportField(field=path, source="format", claim_value=value)
        for path, value in _leaves(claim.model_dump(mode="json"))
        if path not in failing
    ]
    return valid, invalid


def _reference_fields(
    validation: ClaimValidation | None,
) -> tuple[list[ReportField], list[ReportField]]:
    """Return (valid, invalid) reference fields for one claim."""
    valid: list[ReportField] = []
    invalid: list[ReportField] = []
    for section in validation.sections if validation else []:
        if section.reason is not None:
            invalid.append(
                ReportField(
                    field=section.section,
                    source=section.table,
                    reason=section.reason,
                    claim_value=section.lookup_value,
                )
            )
        for result in section.fields:
            if result.status not in ("valid", "invalid"):
                continue
            item = ReportField(
                field=result.field,
                source=section.table,
                reason=result.reason,
                claim_value=result.claim_value,
                reference_value=result.reference_value,
            )
            (valid if result.status == "valid" else invalid).append(item)
    return valid, invalid


def _entry(claim: ClaimRecord, validation: ClaimValidation | None) -> ClaimReportEntry:
    format_valid, format_invalid = _format_fields(claim)
    ref_valid, ref_invalid = _reference_fields(validation)
    invalid = format_invalid + ref_invalid
    sections = validation.sections if validation else []
    status = "valid" if not invalid and claim.intake.status == "valid" else "invalid"
    return ClaimReportEntry(
        source_file=claim.intake.source_file,
        claim_id=claim.claim_id,
        status=status,
        intake=claim.intake,
        sections=sections,
        valid_fields=format_valid + ref_valid,
        invalid_fields=invalid,
    )


def build_report(
    intake: IntakeResponse,
    validation: ValidationResponse,
    *,
    claims_folder: str,
    reference_database: str,
    now: Callable[[], datetime] = datetime.now,
) -> ValidationReport:
    """Merge the intake and validation results into one ValidationReport."""
    by_file = {item.source_file: item for item in validation.claims}
    entries = [_entry(claim, by_file.get(claim.intake.source_file)) for claim in intake.claims]
    valid_claims = sum(1 for entry in entries if entry.status == "valid")
    totals = ReportTotals(
        claims_checked=len(entries),
        valid_claims=valid_claims,
        invalid_claims=len(entries) - valid_claims,
        valid_fields=sum(len(entry.valid_fields) for entry in entries),
        invalid_fields=sum(len(entry.invalid_fields) for entry in entries),
    )
    return ValidationReport(
        generated_at=now().isoformat(timespec="seconds"),
        claims_folder=claims_folder,
        reference_database=reference_database,
        totals=totals,
        claims=entries,
    )


def save_report(
    report: ValidationReport,
    reports_folder: Path,
    now: Callable[[], datetime] = datetime.now,
) -> Path:
    """Write the report to a new file in `reports_folder` and return its path.

    An existing file is never overwritten: a clash adds -1, -2 and so on to the name.
    """
    reports_folder.mkdir(parents=True, exist_ok=True)
    stamp = now().strftime("%Y%m%d-%H%M%S")
    text = report.model_dump_json(indent=2)
    counter = 0
    while True:
        suffix = f"-{counter}" if counter else ""
        path = reports_folder / f"validation-report-{stamp}{suffix}.json"
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(text)
            return path
        except FileExistsError:
            counter += 1


def _summary(report: ValidationReport, path: Path) -> str:
    totals = report.totals
    lines = [
        f"Validated {totals.claims_checked} claims: {totals.valid_claims} valid, "
        f"{totals.invalid_claims} invalid (fields: {totals.valid_fields} valid, "
        f"{totals.invalid_fields} invalid)"
    ]
    invalid_entries = [entry for entry in report.claims if entry.status == "invalid"]
    if invalid_entries:
        lines.append("Invalid claims:")
        for entry in invalid_entries:
            details = ", ".join(f"{item.field} ({item.reason})" for item in entry.invalid_fields)
            lines.append(f"  {entry.source_file}: {details or entry.intake.status}")
    lines.append(f"Report saved: {path}")
    return "\n".join(lines)


def run_report(
    intake: IntakeResponse,
    validation: ValidationResponse,
    *,
    claims_folder: str,
    reference_database: str,
    reports_folder: Path,
    write: Callable[[str], None] = print,
    now: Callable[[], datetime] = datetime.now,
) -> tuple[ValidationReport, Path, str]:
    """Build and save the report, print the console summary and return all three."""
    report = build_report(
        intake,
        validation,
        claims_folder=claims_folder,
        reference_database=reference_database,
        now=now,
    )
    path = save_report(report, reports_folder, now)
    text = _summary(report, path)
    write(text)
    return report, path, text
