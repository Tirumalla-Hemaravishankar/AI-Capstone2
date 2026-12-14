"""Tests for the plain parsers and patterns in claims.rules."""

from datetime import date

import pytest

from claims.rules import (
    COUNTRY_PATTERN,
    CPT_PATTERNS,
    CURRENCY_PATTERN,
    HCPCS_PATTERN,
    ICD10_PATTERN,
    ID_PATTERN,
    clean,
    parse_amount,
    parse_bool,
    parse_date,
    parse_quantity,
)


@pytest.mark.parametrize("written", ["2026-11-15", "11/15/2026", "November 15, 2026"])
def test_parse_date_formats(written: str) -> None:
    assert parse_date(written) == date(2026, 11, 15)


def test_parse_date_rejects_impossible_date() -> None:
    assert parse_date("02/30/2026") is None


@pytest.mark.parametrize(
    ("written", "expected"),
    [("$1,250.00", 1250.0), ("₹1,200.00", 1200.0), ("Rs. 950", 950.0), ("INR 2150", 2150.0)],
)
def test_parse_amount(written: str, expected: float) -> None:
    assert parse_amount(written) == expected


@pytest.mark.parametrize("written", ["abc", "-5", "inf", "nan"])
def test_parse_amount_rejects(written: str) -> None:
    assert parse_amount(written) is None


@pytest.mark.parametrize(("written", "expected"), [("1", 1), ("3", 3)])
def test_parse_quantity(written: str, expected: int) -> None:
    assert parse_quantity(written) == expected


@pytest.mark.parametrize("written", ["0", "1.5", "-2", "two"])
def test_parse_quantity_rejects(written: str) -> None:
    assert parse_quantity(written) is None


@pytest.mark.parametrize("written", ["true", "Yes", "In network"])
def test_parse_bool_true(written: str) -> None:
    assert parse_bool(written) is True


@pytest.mark.parametrize("written", ["false", "no", "Out of network"])
def test_parse_bool_false(written: str) -> None:
    assert parse_bool(written) is False


def test_parse_bool_unknown() -> None:
    assert parse_bool("maybe") is None


@pytest.mark.parametrize("written", ["N/A", "unknown", "-", "   ", None])
def test_clean_placeholders(written: str | None) -> None:
    assert clean(written) is None


def test_clean_keeps_real_value() -> None:
    assert clean("  NA-12345 ") == "NA-12345"


def test_id_pattern() -> None:
    assert ID_PATTERN.match("CLM-2026-00001")
    assert not ID_PATTERN.match("CLM 1")
    assert not ID_PATTERN.match("C" * 31)


@pytest.mark.parametrize("code", ["J06.9", "S93.401A", "R51"])
def test_icd10_accepts(code: str) -> None:
    assert ICD10_PATTERN.match(code)


@pytest.mark.parametrize("code", ["12345", "J209"])
def test_icd10_rejects(code: str) -> None:
    assert not ICD10_PATTERN.match(code)


def test_cpt_and_hcpcs_patterns() -> None:
    assert any(p.match("99213") for p in CPT_PATTERNS)
    assert any(p.match("0001F") for p in CPT_PATTERNS)
    assert not any(p.match("9921") for p in CPT_PATTERNS)
    assert HCPCS_PATTERN.match("J1100")
    assert not HCPCS_PATTERN.match("99213")


def test_currency_pattern() -> None:
    assert CURRENCY_PATTERN.match("INR")
    assert CURRENCY_PATTERN.match("USD")
    assert not CURRENCY_PATTERN.match("RUPEE")
    assert not CURRENCY_PATTERN.match("in")


def test_country_pattern() -> None:
    assert COUNTRY_PATTERN.match("IN")
    assert COUNTRY_PATTERN.match("US")
    assert not COUNTRY_PATTERN.match("IND")
