"""Models for reference validation and the validation report (see data-model.md)."""

from typing import Literal

from pydantic import BaseModel, Field

from claims.models import IntakeInfo

Value = str | float | bool | None


class FieldResult(BaseModel):
    """The outcome of comparing one claim field with the reference tables."""

    field: str
    status: Literal["valid", "invalid", "not_provided", "not_checked"]
    reason: str | None = None
    claim_value: Value = None
    reference_value: Value = None


class SectionResult(BaseModel):
    """The outcome for the patient, provider or policy section of one claim."""

    section: Literal["patient", "provider", "policy"]
    table: str
    lookup_key: str
    lookup_value: str | None = None
    record_found: bool = False
    status: Literal["valid", "invalid"] = "invalid"
    reason: str | None = None
    fields: list[FieldResult] = Field(default_factory=list)


class ClaimValidation(BaseModel):
    """The three section results for one claim."""

    source_file: str
    claim_id: str | None = None
    sections: list[SectionResult] = Field(default_factory=list)


class ValidationResponse(BaseModel):
    """What the Validation Agent hands to the Report Agent."""

    claims: list[ClaimValidation] = Field(default_factory=list)


class ReportField(BaseModel):
    """One valid or invalid field in the report."""

    field: str
    source: str
    reason: str | None = None
    claim_value: Value = None
    reference_value: Value = None


class ClaimReportEntry(BaseModel):
    """One claim in the report."""

    source_file: str
    claim_id: str | None = None
    status: Literal["valid", "invalid"]
    intake: IntakeInfo
    sections: list[SectionResult] = Field(default_factory=list)
    valid_fields: list[ReportField] = Field(default_factory=list)
    invalid_fields: list[ReportField] = Field(default_factory=list)


class ReportTotals(BaseModel):
    """Run totals."""

    claims_checked: int = 0
    valid_claims: int = 0
    invalid_claims: int = 0
    valid_fields: int = 0
    invalid_fields: int = 0


class ValidationReport(BaseModel):
    """The JSON report for one run."""

    generated_at: str
    claims_folder: str
    reference_database: str
    totals: ReportTotals
    claims: list[ClaimReportEntry] = Field(default_factory=list)
