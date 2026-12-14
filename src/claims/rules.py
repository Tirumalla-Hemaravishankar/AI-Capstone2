"""Plain parsers and patterns used to check claim field values (no AI, no framework)."""

import math
import re
from datetime import date, datetime

DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y")
CURRENCY_MARKS = ("Rs.", "INR", "$", "₹", ",")
TRUE_WORDS = frozenset({"true", "yes", "y", "in network", "in-network"})
FALSE_WORDS = frozenset({"false", "no", "n", "out of network", "out-of-network"})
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

ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,30}$")
PERSON_NAME_PATTERN = re.compile(r"^[A-Za-z .'-]+$")
ICD10_PATTERN = re.compile(r"^[A-Z][0-9][A-Z0-9](\.[A-Z0-9]{1,4})?$")
CPT_PATTERNS = (re.compile(r"^\d{5}$"), re.compile(r"^\d{4}[A-Z]$"))
HCPCS_PATTERN = re.compile(r"^[A-Z]\d{4}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
COUNTRY_PATTERN = re.compile(r"^[A-Z]{2}$")


def clean(value: str | None) -> str | None:
    """Return the stripped value, or None if it is blank or a placeholder such as 'N/A'."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or stripped.rstrip(".").strip().lower() in PLACEHOLDER_VALUES:
        return None
    return stripped


def has_letter(value: str) -> bool:
    """Return True if the value contains at least one letter."""
    return any(ch.isalpha() for ch in value)


def parse_date(value: str) -> date | None:
    """Return the date for a supported format, or None if it is not a real date."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_number(value: str) -> float | None:
    """Return a finite number after removing currency marks, or None."""
    cleaned = value
    for mark in CURRENCY_MARKS:
        cleaned = cleaned.replace(mark, "")
    try:
        number = float(cleaned.strip())
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def parse_amount(value: str) -> float | None:
    """Return a non-negative amount, or None if the value is not one."""
    number = parse_number(value)
    return number if number is not None and number >= 0 else None


def parse_quantity(value: str) -> int | None:
    """Return a whole number greater than zero, or None."""
    stripped = value.strip()
    return int(stripped) if stripped.isdigit() and int(stripped) > 0 else None


def parse_bool(value: str) -> bool | None:
    """Return True/False for yes/no style words, or None if the value is not one."""
    word = value.strip().lower()
    if word in TRUE_WORDS:
        return True
    if word in FALSE_WORDS:
        return False
    return None
