"""Tests for the plain comparison rules."""

from claims.compare import is_valid_date, same_bool, same_date, same_number, same_text


def test_same_text_ignores_case_and_spaces() -> None:
    assert same_text("ananya  rao", "Ananya Rao")
    assert not same_text("Ananya Rao", "Ananya Roa")


def test_same_number_tolerance() -> None:
    assert same_number(1500.00, 1500.009)
    assert not same_number(1500.00, 1500.02)


def test_same_date() -> None:
    assert same_date("2026-11-15", "2026-11-15")
    assert not same_date("2026-11-15", "2026-11-16")
    assert not same_date("2026-11-15", "not a date")


def test_same_bool_maps_stored_ints() -> None:
    assert same_bool(True, 1)
    assert same_bool(False, 0)
    assert not same_bool(True, 0)


def test_none_on_one_side_is_never_same() -> None:
    assert not same_text(None, "a")
    assert not same_text("a", None)
    assert not same_number(None, 1.0)
    assert not same_date("2026-01-01", None)
    assert not same_bool(None, 1)
    assert not same_bool(True, None)


def test_is_valid_date() -> None:
    assert is_valid_date("2026-02-28")
    assert not is_valid_date("2026-02-30")
    assert not is_valid_date(None)
