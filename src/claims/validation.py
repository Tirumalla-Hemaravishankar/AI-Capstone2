"""Plain-Python validation and normalization of extracted claim fields."""

import math
from datetime import date, datetime

from claims.models import ClaimExtraction, ClaimRecord

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y")
REQUIRED_TEXT_FIELDS = ("claim_id", "member_id", "provider_npi", "date_of_service", "billed_amount")
# Text a model may return instead of leaving a field empty. Compared case-insensitively.
PLACEHOLDER_VALUES = frozenset(
    {
        "n/a",
        "na",
        "none",
        "null",
        "nil",
        "unknown",
        "missing",
        "not provided",
        "not available",
        "not applicable",
        "not specified",
        "not given",
        "not stated",
        "-",
        "--",
        "?",
    }
)


def parse_date(value: str) -> date | None:
    """Return the date for a supported format, or None if it is not a real date."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str) -> float | None:
    """Return a non-negative dollar amount, or None if the value is not one."""
    cleaned = value.replace("$", "").replace(",", "").strip()
    try:
        amount = float(cleaned)
    except ValueError:
        return None
    return amount if math.isfinite(amount) and amount >= 0 else None


def _clean(value: str | None) -> str | None:
    """Return the stripped value, or None if it is blank or a placeholder such as 'N/A'."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or stripped.rstrip(".").strip().lower() in PLACEHOLDER_VALUES:
        return None
    return stripped


def validate_extraction(extraction: ClaimExtraction, source_file: str) -> ClaimRecord:
    """Check required fields and values, normalize them and build a ClaimRecord."""
    fields = {
        name: _clean(getattr(extraction, name))
        for name in (
            "claim_id",
            "member_id",
            "member_name",
            "member_dob",
            "provider_name",
            "provider_npi",
            "date_of_service",
            "billed_amount",
        )
    }
    procedure_codes = [c for c in map(_clean, extraction.procedure_codes) if c]
    diagnosis_codes = [c for c in map(_clean, extraction.diagnosis_codes) if c]
    problems: list[str] = []

    for name in REQUIRED_TEXT_FIELDS:
        if fields[name] is None:
            problems.append(f"{name}: missing")
    if not procedure_codes:
        problems.append("procedure_codes: missing")

    normalized_dates: dict[str, str | None] = {}
    for name in ("date_of_service", "member_dob"):
        raw = fields[name]
        parsed = parse_date(raw) if raw else None
        if raw and parsed is None:
            problems.append(f"{name}: not a valid date ({raw})")
        normalized_dates[name] = parsed.isoformat() if parsed else None

    amount: float | None = None
    if fields["billed_amount"]:
        amount = parse_amount(fields["billed_amount"])
        if amount is None:
            problems.append(f"billed_amount: not a non-negative number ({fields['billed_amount']})")

    npi = fields["provider_npi"]
    if npi and not (len(npi) == 10 and npi.isdigit()):
        problems.append("provider_npi: must be exactly 10 digits")

    return ClaimRecord(
        source_file=source_file,
        claim_id=fields["claim_id"],
        member_id=fields["member_id"],
        member_name=fields["member_name"],
        member_dob=normalized_dates["member_dob"],
        provider_name=fields["provider_name"],
        provider_npi=npi,
        date_of_service=normalized_dates["date_of_service"],
        diagnosis_codes=diagnosis_codes,
        procedure_codes=procedure_codes,
        billed_amount=amount,
        status="invalid" if problems else "valid",
        problems=problems,
    )


def invalid_record(source_file: str, reason: str) -> ClaimRecord:
    """Build an invalid record for a file that could not be read or extracted."""
    return ClaimRecord(source_file=source_file, status="invalid", problems=[reason])
