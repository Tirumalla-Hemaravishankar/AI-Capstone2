"""Data models shared by the claim intake agents.

Two trees mirror the nested claim schema:
- `ClaimExtraction` is what the LLM fills: only fields intake owns, every value a string as
  written. It has no adjudication, claim status or payment totals, so the model cannot fill them.
- `ClaimRecord` is what the Intake Agent returns: the full schema, normalized, with an
  `intake` block first. Adjudication and payment fields stay None until later agents fill them.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


def _text(description: str) -> Any:
    """Return an optional text field with a description that guides the LLM."""
    return Field(default=None, description=description)


# Extraction side (LLM output, values as written)


class ExtractedPolicy(BaseModel):
    """Insurance policy details as written in the claim document."""

    policy_number: str | None = _text("Policy number.")
    plan_name: str | None = _text("Plan name.")
    insurer_name: str | None = _text("Insurance company name.")
    settlement_mode: str | None = _text("Settlement mode, for example cashless or reimbursement.")
    deductible_remaining: str | None = _text("Deductible remaining, as written.")
    copay_percentage: str | None = _text("Copay or coinsurance percentage, as written.")


class ExtractedAddress(BaseModel):
    """Provider address as written."""

    street: str | None = _text("Street address.")
    city: str | None = _text("City.")
    state: str | None = _text("State or province.")
    postal_code: str | None = _text("Postal or ZIP code.")
    country: str | None = _text("Country, as written.")


class ExtractedPatient(BaseModel):
    """Patient (member) details as written."""

    patient_id: str | None = _text("Patient or member ID.")
    name: str | None = _text("Patient full name.")
    date_of_birth: str | None = _text("Patient date of birth, as written.")
    gender: str | None = _text("Patient gender, as written.")
    policy: ExtractedPolicy | None = None


class ExtractedProvider(BaseModel):
    """Provider details as written."""

    provider_id: str | None = _text("Provider ID.")
    name: str | None = _text("Provider or facility name.")
    npi_or_reg_id: str | None = _text("Provider NPI or registration ID.")
    specialty: str | None = _text("Provider specialty.")
    in_network: str | None = _text("Whether the provider is in network, as written.")
    address: ExtractedAddress | None = None


class ExtractedDiagnosis(BaseModel):
    """One diagnosis as written."""

    sequence: str | None = _text("Diagnosis sequence number, if numbered.")
    code_system: str | None = _text("Code system, for example ICD-10.")
    code: str | None = _text("Diagnosis code only, without description.")
    description: str | None = _text("Diagnosis description.")


class ExtractedLineItem(BaseModel):
    """One billed service line as written."""

    line_number: str | None = _text("Line number, if numbered.")
    service_code_system: str | None = _text("Service code system, for example CPT or HCPCS.")
    service_code: str | None = _text("Service or procedure code only.")
    description: str | None = _text("Service description.")
    quantity: str | None = _text("Quantity or units, as written.")
    unit_charge: str | None = _text("Charge per unit, as written.")
    total_charge: str | None = _text("Total charge for the line, as written.")
    diagnosis_pointers: list[str] = Field(
        default_factory=list, description="Diagnosis sequence numbers this line refers to."
    )


class ClaimExtraction(BaseModel):
    """Intake-owned claim fields extracted from one Markdown claim document."""

    claim_id: str | None = _text("Claim ID or claim number.")
    claim_type: str | None = _text("Claim type, for example outpatient or inpatient.")
    submitted_date: str | None = _text("Date the claim was submitted, as written.")
    service_date_start: str | None = _text("First date of service, as written.")
    service_date_end: str | None = _text("Last date of service, as written.")
    currency: str | None = _text("Currency code, for example INR or USD.")
    patient: ExtractedPatient | None = None
    provider: ExtractedProvider | None = None
    diagnoses: list[ExtractedDiagnosis] = Field(default_factory=list)
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    total_billed: str | None = _text("Total billed amount for the claim, as written.")


# Record side (normalized, full schema)


class IntakeInfo(BaseModel):
    """The intake result for one claim file."""

    source_file: str
    status: Literal["valid", "invalid"]
    problems: list[str] = Field(default_factory=list)


class Policy(BaseModel):
    policy_number: str | None = None
    plan_name: str | None = None
    insurer_name: str | None = None
    settlement_mode: str | None = None
    deductible_remaining: float | None = None
    copay_percentage: float | None = None


class Patient(BaseModel):
    patient_id: str | None = None
    name: str | None = None
    date_of_birth: str | None = None
    gender: str | None = None
    policy: Policy | None = None


class Address(BaseModel):
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


class Provider(BaseModel):
    provider_id: str | None = None
    name: str | None = None
    npi_or_reg_id: str | None = None
    specialty: str | None = None
    in_network: bool | None = None
    address: Address | None = None


class Diagnosis(BaseModel):
    sequence: int
    code_system: str
    code: str | None = None
    description: str | None = None


class Adjudication(BaseModel):
    """Filled by the Claim Adjudication agent; always None from intake."""

    allowed_amount: float | None = None
    deductible_applied: float | None = None
    copay_applied: float | None = None
    plan_paid: float | None = None
    patient_responsibility: float | None = None
    adjustment_reason_codes: list[str] = Field(default_factory=list)


class LineItem(BaseModel):
    line_number: int
    service_code_system: str | None = None
    service_code: str | None = None
    description: str | None = None
    quantity: int | None = None
    unit_charge: float | None = None
    total_charge: float | None = None
    diagnosis_pointers: list[int] = Field(default_factory=list)
    adjudication: Adjudication | None = None


class Totals(BaseModel):
    """Only total_billed comes from intake; the rest are filled by later agents."""

    total_billed: float | None = None
    total_allowed: float | None = None
    total_plan_paid: float | None = None
    total_patient_responsibility: float | None = None


class ClaimRecord(BaseModel):
    """One claim in the nested schema, produced by the Intake Agent."""

    intake: IntakeInfo
    claim_id: str | None = None
    claim_type: str | None = None
    status: str | None = None
    submitted_date: str | None = None
    service_date_start: str | None = None
    service_date_end: str | None = None
    currency: str | None = None
    patient: Patient | None = None
    provider: Provider | None = None
    diagnoses: list[Diagnosis] = Field(default_factory=list)
    line_items: list[LineItem] = Field(default_factory=list)
    totals: Totals = Field(default_factory=Totals)


class IntakeResponse(BaseModel):
    """What the Intake Agent hands to the Output Agent."""

    folder: str
    claims: list[ClaimRecord] = Field(default_factory=list)
    files_read: int = 0
    valid_count: int = 0
    invalid_count: int = 0
