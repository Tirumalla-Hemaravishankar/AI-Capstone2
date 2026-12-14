"""Plain-Python validation and normalization of an extracted claim into the nested schema.

Every field that has a value is checked against the spec's Field Validation Rules table;
required fields must be present; line totals and the claim total must add up. All problems
are collected with full field paths (for example `line_items[2].service_code`) and reported
together. Adjudication and payment fields are never set here: they stay None for later agents.
"""

from collections.abc import Callable
from datetime import date

from claims.models import (
    Address,
    ClaimExtraction,
    ClaimRecord,
    Diagnosis,
    ExtractedLineItem,
    ExtractedPatient,
    ExtractedProvider,
    IntakeInfo,
    LineItem,
    Patient,
    Policy,
    Provider,
    Totals,
)
from claims.rules import (
    COUNTRY_PATTERN,
    CPT_PATTERNS,
    CURRENCY_PATTERN,
    HCPCS_PATTERN,
    ICD10_PATTERN,
    ID_PATTERN,
    PERSON_NAME_PATTERN,
    clean,
    has_letter,
    parse_amount,
    parse_bool,
    parse_date,
    parse_number,
    parse_quantity,
)

TOLERANCE = 0.01
ID_RULE = "only letters, digits and hyphens, up to 30 characters"
NAME_RULE = "only letters, spaces, hyphens, apostrophes and periods, with at least one letter"
SERVICE_CODE_SYSTEMS = ("CPT", "HCPCS", "OTHER")

Problems = list[str]


# Single-value checks. Each returns the normalized value and appends problems for `path`.


def _id(path: str, raw: str | None, problems: Problems) -> str | None:
    value = clean(raw)
    if value and not ID_PATTERN.match(value):
        problems.append(f"{path}: {ID_RULE}")
    return value


def _named(path: str, raw: str | None, problems: Problems) -> str | None:
    value = clean(raw)
    if value and not has_letter(value):
        problems.append(f"{path}: must contain a letter")
    return value


def _person_name(path: str, raw: str | None, problems: Problems) -> str | None:
    value = clean(raw)
    if value and not (PERSON_NAME_PATTERN.match(value) and has_letter(value)):
        problems.append(f"{path}: {NAME_RULE}")
    return value


def _date(path: str, raw: str | None, today: date, problems: Problems) -> date | None:
    value = clean(raw)
    if not value:
        return None
    parsed = parse_date(value)
    if parsed is None:
        problems.append(f"{path}: not a valid date ({value})")
    elif parsed > today:
        problems.append(f"{path}: in the future")
    return parsed


def _amount(path: str, raw: str | None, problems: Problems, positive: bool) -> float | None:
    value = clean(raw)
    if not value:
        return None
    amount = parse_amount(value)
    if amount is None:
        problems.append(f"{path}: must be a number zero or greater")
    elif positive and amount == 0:
        problems.append(f"{path}: must be greater than zero")
        return None
    return amount


def _percentage(path: str, raw: str | None, problems: Problems) -> float | None:
    value = clean(raw)
    if not value:
        return None
    number = parse_number(value.replace("%", ""))
    if number is None or not 0 <= number <= 100:
        problems.append(f"{path}: must be a number from 0 to 100")
        return None
    return number


def _code(
    path: str,
    raw: str | None,
    problems: Problems,
    pattern_check: Callable[[str], object],
    label: str,
) -> str | None:
    value = clean(raw)
    code = value.upper() if value else None
    if code and not pattern_check(code):
        problems.append(f"{path}: {code} is not a valid {label} code")
    return code


def _require(path: str, value: object, problems: Problems) -> None:
    if value is None:
        problems.append(f"{path}: missing")


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _money(value: float) -> str:
    return f"{value:.2f}"


# Sections. Each returns its normalized part and appends problems in schema order.


def _patient(
    raw: ExtractedPatient | None, start: date | None, today: date, problems: Problems
) -> Patient | None:
    patient_id = _id("patient.patient_id", raw.patient_id if raw else None, problems)
    _require("patient.patient_id", patient_id, problems)
    if raw is None:
        return None
    name = _person_name("patient.name", raw.name, problems)
    dob = _date("patient.date_of_birth", raw.date_of_birth, today, problems)
    if dob and start and dob > start:
        problems.append("patient.date_of_birth: after service_date_start")
    policy = None
    if raw.policy is not None:
        p = raw.policy
        policy = Policy(
            policy_number=_id("patient.policy.policy_number", p.policy_number, problems),
            plan_name=_named("patient.policy.plan_name", p.plan_name, problems),
            insurer_name=_named("patient.policy.insurer_name", p.insurer_name, problems),
            settlement_mode=clean(p.settlement_mode),
            deductible_remaining=_amount(
                "patient.policy.deductible_remaining", p.deductible_remaining, problems, False
            ),
            copay_percentage=_percentage(
                "patient.policy.copay_percentage", p.copay_percentage, problems
            ),
        )
    return Patient(
        patient_id=patient_id,
        name=name,
        date_of_birth=_iso(dob),
        gender=clean(raw.gender),
        policy=policy,
    )


def _provider(raw: ExtractedProvider | None, problems: Problems) -> Provider | None:
    reg_id = clean(raw.npi_or_reg_id) if raw else None
    _require("provider.npi_or_reg_id", reg_id, problems)
    if reg_id and not ID_PATTERN.match(reg_id):
        problems.append(f"provider.npi_or_reg_id: {ID_RULE}")
    elif reg_id and reg_id.isdigit() and len(reg_id) != 10:
        problems.append("provider.npi_or_reg_id: an all-digit ID must be a 10-digit NPI")
    if raw is None:
        return None
    provider_id = _id("provider.provider_id", raw.provider_id, problems)
    name = _named("provider.name", raw.name, problems)
    in_network = None
    network_text = clean(raw.in_network)
    if network_text:
        in_network = parse_bool(network_text)
        if in_network is None:
            problems.append("provider.in_network: must be true or false")
    address = None
    if raw.address is not None:
        a = raw.address
        country = clean(a.country)
        country = country.upper() if country else None
        if country and not COUNTRY_PATTERN.match(country):
            problems.append("provider.address.country: must be a two-letter ISO 3166 code")
        address = Address(
            street=clean(a.street),
            city=clean(a.city),
            state=clean(a.state),
            postal_code=clean(a.postal_code),
            country=country,
        )
    return Provider(
        provider_id=provider_id,
        name=name,
        npi_or_reg_id=reg_id,
        specialty=clean(raw.specialty),
        in_network=in_network,
        address=address,
    )


def _diagnoses(extraction: ClaimExtraction, problems: Problems) -> list[Diagnosis]:
    diagnoses = []
    for position, raw in enumerate(extraction.diagnoses, start=1):
        path = f"diagnoses[{position}]"
        sequence_text = clean(raw.sequence)
        sequence = int(sequence_text) if sequence_text and sequence_text.isdigit() else position
        system = (clean(raw.code_system) or "ICD-10").upper().replace("ICD10", "ICD-10")
        if system != "ICD-10":
            problems.append(f"{path}.code_system: must be ICD-10")
        code = _code(f"{path}.code", raw.code, problems, ICD10_PATTERN.match, "ICD-10")
        diagnoses.append(
            Diagnosis(
                sequence=sequence,
                code_system=system,
                code=code,
                description=clean(raw.description),
            )
        )
    return diagnoses


def _is_cpt(code: str) -> bool:
    return any(pattern.match(code) for pattern in CPT_PATTERNS)


def _is_hcpcs(code: str) -> bool:
    return bool(HCPCS_PATTERN.match(code))


def _service_code(
    path: str, raw: ExtractedLineItem, problems: Problems
) -> tuple[str | None, str | None]:
    """Return (code system, code), inferring CPT or HCPCS when the system is missing."""
    system_text = clean(raw.service_code_system)
    system = system_text.upper() if system_text else None
    if system and system not in SERVICE_CODE_SYSTEMS:
        problems.append(f"{path}.service_code_system: must be CPT, HCPCS or OTHER")
    code_path = f"{path}.service_code"
    if system == "OTHER":
        value = clean(raw.service_code)
        return system, value
    if system == "CPT":
        return system, _code(code_path, raw.service_code, problems, _is_cpt, "CPT")
    if system == "HCPCS":
        return system, _code(code_path, raw.service_code, problems, _is_hcpcs, "HCPCS")
    code = _code(
        code_path, raw.service_code, problems, lambda c: _is_cpt(c) or _is_hcpcs(c), "CPT or HCPCS"
    )
    if code and system is None:
        system = "CPT" if _is_cpt(code) else "HCPCS" if _is_hcpcs(code) else None
    return system, code


def _line_items(
    extraction: ClaimExtraction, sequences: set[int], problems: Problems
) -> list[LineItem]:
    _require("line_items", extraction.line_items or None, problems)
    lines = []
    for position, raw in enumerate(extraction.line_items, start=1):
        path = f"line_items[{position}]"
        number_text = clean(raw.line_number)
        line_number = int(number_text) if number_text and number_text.isdigit() else position
        system, code = _service_code(path, raw, problems)
        _require(f"{path}.service_code", code, problems)
        quantity = None
        quantity_text = clean(raw.quantity)
        if quantity_text:
            quantity = parse_quantity(quantity_text)
            if quantity is None:
                problems.append(f"{path}.quantity: must be a whole number greater than zero")
        unit_charge = _amount(f"{path}.unit_charge", raw.unit_charge, problems, False)
        total_text = clean(raw.total_charge)
        total = _amount(f"{path}.total_charge", raw.total_charge, problems, True)
        if total_text is None:
            _require(f"{path}.total_charge", None, problems)
        elif total is not None and quantity is not None and unit_charge is not None:
            expected = quantity * unit_charge
            if round(abs(total - expected), 2) > TOLERANCE:
                problems.append(
                    f"{path}.total_charge: {_money(total)} does not equal "
                    f"quantity x unit_charge {_money(expected)}"
                )
        pointers = []
        for pointer_text in map(clean, raw.diagnosis_pointers):
            if not pointer_text:
                continue
            if pointer_text.isdigit() and int(pointer_text) in sequences:
                pointers.append(int(pointer_text))
            else:
                problems.append(
                    f"{path}.diagnosis_pointers: {pointer_text} does not match a diagnosis sequence"
                )
        lines.append(
            LineItem(
                line_number=line_number,
                service_code_system=system,
                service_code=code,
                description=clean(raw.description),
                quantity=quantity,
                unit_charge=unit_charge,
                total_charge=total,
                diagnosis_pointers=pointers,
            )
        )
    return lines


def _totals(raw_total: str | None, lines: list[LineItem], problems: Problems) -> Totals:
    total_text = clean(raw_total)
    _require("totals.total_billed", total_text, problems)
    total = _amount("totals.total_billed", raw_total, problems, True)
    line_totals = [line.total_charge for line in lines]
    if total is not None and lines and all(t is not None for t in line_totals):
        expected = sum(t for t in line_totals if t is not None)
        if round(abs(total - expected), 2) > TOLERANCE:
            problems.append(
                f"totals.total_billed: {_money(total)} does not equal "
                f"sum of line totals {_money(expected)}"
            )
    return Totals(total_billed=total)


def validate_extraction(
    extraction: ClaimExtraction, source_file: str, today: date | None = None
) -> ClaimRecord:
    """Check and normalize an extraction into a nested ClaimRecord.

    `today` is used for future-date checks and defaults to the current date.
    """
    today = today or date.today()
    problems: Problems = []

    claim_id = _id("claim_id", extraction.claim_id, problems)
    _require("claim_id", claim_id, problems)
    start = _date("service_date_start", extraction.service_date_start, today, problems)
    _require("service_date_start", clean(extraction.service_date_start), problems)
    end = _date("service_date_end", extraction.service_date_end, today, problems)
    if end and start and end < start:
        problems.append("service_date_end: before service_date_start")
    submitted = _date("submitted_date", extraction.submitted_date, today, problems)
    if submitted and start and submitted < start:
        problems.append("submitted_date: before service_date_start")
    currency_text = clean(extraction.currency)
    currency = currency_text.upper() if currency_text else None
    _require("currency", currency, problems)
    if currency and not CURRENCY_PATTERN.match(currency):
        problems.append("currency: must be a three-letter ISO 4217 code")

    patient = _patient(extraction.patient, start, today, problems)
    provider = _provider(extraction.provider, problems)
    diagnoses = _diagnoses(extraction, problems)
    lines = _line_items(extraction, {d.sequence for d in diagnoses}, problems)
    totals = _totals(extraction.total_billed, lines, problems)

    return ClaimRecord(
        intake=IntakeInfo(
            source_file=source_file,
            status="invalid" if problems else "valid",
            problems=problems,
        ),
        claim_id=claim_id,
        claim_type=clean(extraction.claim_type),
        submitted_date=_iso(submitted),
        service_date_start=_iso(start),
        service_date_end=_iso(end),
        currency=currency,
        patient=patient,
        provider=provider,
        diagnoses=diagnoses,
        line_items=lines,
        totals=totals,
    )


def invalid_record(source_file: str, reason: str) -> ClaimRecord:
    """Build an invalid record for a file that could not be read or extracted."""
    return ClaimRecord(
        intake=IntakeInfo(source_file=source_file, status="invalid", problems=[reason])
    )
