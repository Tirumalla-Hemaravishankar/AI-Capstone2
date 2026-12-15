"""Validation Agent: compares claim details with the reference tables.

Plain Python, no LLM. For each claim it builds a patient, provider and policy section by
looking the record up in SQLite and comparing the mapped fields (data-model.md "Field
mapping"). The database is only read. Claim values are never logged.
"""

import sqlite3
from collections.abc import Callable
from typing import Any

from claims.compare import is_valid_date, same_bool, same_date, same_number, same_text
from claims.models import ClaimRecord, IntakeResponse
from claims.reference_db import (
    PATIENT_TABLE,
    POLICY_TABLE,
    PROVIDER_TABLE,
    check_schema,
    find_patient,
    find_policy,
    find_provider,
)
from claims.validation_models import (
    ClaimValidation,
    FieldResult,
    SectionResult,
    ValidationResponse,
)

Same = Callable[[Any, Any], bool]

# (claim field path, reference column, comparison)
PATIENT_FIELDS: list[tuple[str, str, Same]] = [
    ("patient.name", "name", same_text),
    ("patient.date_of_birth", "date_of_birth", same_date),
    ("patient.gender", "gender", same_text),
]
PROVIDER_FIELDS: list[tuple[str, str, Same]] = [
    ("provider.name", "name", same_text),
    ("provider.npi_or_reg_id", "npi_or_reg_id", same_text),
    ("provider.specialty", "specialty", same_text),
    ("provider.in_network", "in_network", same_bool),
    ("provider.address.street", "street", same_text),
    ("provider.address.city", "city", same_text),
    ("provider.address.state", "state", same_text),
    ("provider.address.postal_code", "postal_code", same_text),
    ("provider.address.country", "country", same_text),
]
POLICY_FIELDS: list[tuple[str, str, Same]] = [
    ("patient.policy.plan_name", "plan_name", same_text),
    ("patient.policy.insurer_name", "insurer_name", same_text),
    ("patient.policy.settlement_mode", "settlement_mode", same_text),
    ("patient.policy.deductible_remaining", "deductible_remaining", same_number),
    ("patient.policy.copay_percentage", "copay_percentage", same_number),
]


def _get(claim: ClaimRecord, path: str) -> Any:
    """Return the value at a dotted path on the claim, or None when any part is missing."""
    value: Any = claim
    for part in path.split("."):
        value = getattr(value, part, None)
        if value is None:
            return None
    return value


def _compare(field: str, claim_value: Any, reference_value: Any, same: Same) -> FieldResult:
    """Compare one field and return its FieldResult."""
    if claim_value is None:
        return FieldResult(field=field, status="not_provided", reference_value=reference_value)
    result = FieldResult(field=field, status="invalid", claim_value=claim_value)
    result.reference_value = reference_value
    if reference_value is None:
        result.reason = "no value on file"
    elif same is same_date and not is_valid_date(reference_value):
        result.reason = "reference value is not a valid date"
    elif same(claim_value, reference_value):
        result.status = "valid"
    else:
        result.reason = "does not match reference"
    if same is same_bool and reference_value is not None:
        result.reference_value = bool(reference_value)
    return result


def _failed_section(
    section: str, table: str, key: str, value: str | None, reason: str, rules: list
) -> SectionResult:
    """Build a section that could not be compared; its fields are not_checked."""
    return SectionResult(
        section=section,  # type: ignore[arg-type]
        table=table,
        lookup_key=key,
        lookup_value=value,
        record_found=reason == "duplicate reference records",
        status="invalid",
        reason=reason,
        fields=[FieldResult(field=path, status="not_checked") for path, _, _ in rules],
    )


def _lookup_failure(rows: list, missing_reason: str) -> str | None:
    """Return the reason a lookup cannot be compared, or None when exactly one row was found."""
    if not rows:
        return missing_reason
    if len(rows) > 1:
        return "duplicate reference records"
    return None


def _finish(section: SectionResult) -> SectionResult:
    """Set the section status from its reason and field results."""
    bad = section.reason is not None or any(f.status == "invalid" for f in section.fields)
    section.status = "invalid" if bad else "valid"
    return section


def _compare_rules(claim: ClaimRecord, row: Any, rules: list[tuple[str, str, Same]]):
    return [_compare(path, _get(claim, path), row[column], same) for path, column, same in rules]


def _patient_section(claim: ClaimRecord, conn: sqlite3.Connection) -> SectionResult:
    patient_id = claim.patient.patient_id if claim.patient else None
    args = ("patient", PATIENT_TABLE, "patient_id", patient_id)
    if not patient_id:
        return _failed_section(*args, "identifier missing", PATIENT_FIELDS)
    rows = find_patient(conn, patient_id)
    reason = _lookup_failure(rows, "patient not found")
    if reason:
        return _failed_section(*args, reason, PATIENT_FIELDS)
    section = SectionResult(
        section="patient", table=PATIENT_TABLE, lookup_key="patient_id", lookup_value=patient_id
    )
    section.record_found = True
    section.fields = _compare_rules(claim, rows[0], PATIENT_FIELDS)
    return _finish(section)


def _provider_section(claim: ClaimRecord, conn: sqlite3.Connection) -> SectionResult:
    provider = claim.provider
    provider_id = provider.provider_id if provider else None
    npi = provider.npi_or_reg_id if provider else None
    key = "provider_id" if provider_id else "npi_or_reg_id"
    value = provider_id or npi
    args = ("provider", PROVIDER_TABLE, key, value)
    if not value:
        return _failed_section(*args, "identifier missing", PROVIDER_FIELDS)
    rows = find_provider(conn, provider_id, npi)
    reason = _lookup_failure(rows, "provider not found")
    if reason:
        return _failed_section(*args, reason, PROVIDER_FIELDS)
    section = SectionResult(
        section="provider", table=PROVIDER_TABLE, lookup_key=key, lookup_value=value
    )
    section.record_found = True
    section.fields = _compare_rules(claim, rows[0], PROVIDER_FIELDS)
    return _finish(section)


def _ownership_and_coverage(claim: ClaimRecord, row: Any) -> list[FieldResult]:
    """Check the policy belongs to the claim's patient and covers the service date."""
    results = []
    patient_id = claim.patient.patient_id if claim.patient else None
    owner = _compare("policy.patient_id", patient_id, row["patient_id"], same_text)
    if owner.status == "invalid":
        owner.reason = "policy belongs to a different patient"
    results.append(owner)

    service_date = claim.service_date_start
    start, end = row["coverage_start"], row["coverage_end"]
    reference = f"{start} to {end or 'open'}"
    coverage = FieldResult(field="policy.coverage", status="valid", claim_value=service_date)
    coverage.reference_value = reference
    if service_date is None:
        coverage = FieldResult(field="policy.coverage", status="not_provided")
    elif not is_valid_date(start) or (end is not None and not is_valid_date(end)):
        coverage.status, coverage.reason = "invalid", "reference value is not a valid date"
    elif service_date < start or (end is not None and service_date > end):
        coverage.status, coverage.reason = "invalid", "service date outside coverage period"
    results.append(coverage)
    return results


def _policy_section(claim: ClaimRecord, conn: sqlite3.Connection) -> SectionResult:
    policy = claim.patient.policy if claim.patient else None
    number = policy.policy_number if policy else None
    args = ("policy", POLICY_TABLE, "policy_number", number)
    rules = POLICY_FIELDS
    if not number:
        return _failed_section(*args, "identifier missing", rules)
    rows = find_policy(conn, number)
    reason = _lookup_failure(rows, "policy not found")
    if reason:
        return _failed_section(*args, reason, rules)
    section = SectionResult(
        section="policy", table=POLICY_TABLE, lookup_key="policy_number", lookup_value=number
    )
    section.record_found = True
    section.fields = _compare_rules(claim, rows[0], rules) + _ownership_and_coverage(claim, rows[0])
    return _finish(section)


def run_validation(response: IntakeResponse, conn: sqlite3.Connection) -> ValidationResponse:
    """Validate every claim in `response` against the reference tables.

    Raises ReferenceDbError before any claim is processed when a table or column is missing.
    """
    check_schema(conn)
    claims = [
        ClaimValidation(
            source_file=claim.intake.source_file,
            claim_id=claim.claim_id,
            sections=[
                _patient_section(claim, conn),
                _provider_section(claim, conn),
                _policy_section(claim, conn),
            ],
        )
        for claim in response.claims
    ]
    return ValidationResponse(claims=claims)
