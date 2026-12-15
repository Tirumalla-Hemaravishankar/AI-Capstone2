"""Plain comparison rules for claim values versus reference values (research.md section 6).

Each function returns True when the two values are the same. When exactly one side is None
they return False, and the caller decides the status (not provided or no value on file).
"""

from datetime import date


def same_text(a: str | None, b: str | None) -> bool:
    """Compare text ignoring case and extra spaces."""
    if a is None or b is None:
        return False
    return " ".join(str(a).split()).casefold() == " ".join(str(b).split()).casefold()


def same_number(a: float | None, b: float | None, tolerance: float = 0.01) -> bool:
    """Compare numbers within an absolute tolerance."""
    if a is None or b is None:
        return False
    try:
        return abs(float(a) - float(b)) <= tolerance + 1e-9
    except (TypeError, ValueError):
        return False


def _parse_date(value: str | None) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def is_valid_date(value: str | None) -> bool:
    """Return True when `value` is a real `YYYY-MM-DD` date."""
    return _parse_date(value) is not None


def same_date(a: str | None, b: str | None) -> bool:
    """Compare two `YYYY-MM-DD` dates; an unreadable date is never the same."""
    first, second = _parse_date(a), _parse_date(b)
    return first is not None and second is not None and first == second


def same_bool(a: bool | None, b: int | bool | None) -> bool:
    """Compare a claim boolean with a stored 0/1 (or boolean) value."""
    if a is None or b is None:
        return False
    return bool(a) == bool(b)
