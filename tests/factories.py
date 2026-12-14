"""Shared synthetic test data: a small nested claim extraction that passes every rule."""

from claims.models import (
    ClaimExtraction,
    ExtractedLineItem,
    ExtractedPatient,
    ExtractedProvider,
)


def complete_extraction(claim_id: str = "CLM-T001", patient_id: str | None = "PAT-T001"):
    """Return a minimal valid ClaimExtraction (service date 2026-03-15, total 150.00)."""
    return ClaimExtraction(
        claim_id=claim_id,
        service_date_start="2026-03-15",
        currency="USD",
        patient=ExtractedPatient(patient_id=patient_id),
        provider=ExtractedProvider(npi_or_reg_id="1234567890"),
        line_items=[ExtractedLineItem(service_code="99213", total_charge="$150.00")],
        total_billed="$150.00",
    )
