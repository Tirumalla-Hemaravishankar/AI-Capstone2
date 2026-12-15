---
name: "speckit-checklist"
description: "Generate a custom checklist for the current feature based on user requirements."
argument-hint: "Domain or focus area for the checklist"
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/checklist.md"
  version: "1.4.9"
user-invocable: true
disable-model-invocation: false
---


Take folder path as "C:\Users\hemaravishankar.t\Documents\claims_intake" And, schema format should be as below:

{
  "claim_id": "CLM-2026-00001",
  "claim_type": "outpatient",
  "status": "approved",
  "submitted_date": "2026-11-18",
  "service_date_start": "2026-11-15",
  "service_date_end": "2026-11-15",
  "currency": "INR",
  "patient": {
    "patient_id": "PAT-10492",
    "name": "Ananya Rao",
    "date_of_birth": "1992-04-22",
    "gender": "F",
    "policy": {
      "policy_number": "POL-IND-000001",
      "plan_name": "Comprehensive Care Plus",
      "insurer_name": "StarShield Health",
      "settlement_mode": "reimbursement",
      "deductible_remaining": 1500.00,
      "copay_percentage": 10
    }
  },
  "provider": {
    "provider_id": "PRV-5555",
    "name": "Apex Diagnostic & Specialty Clinic",
    "npi_or_reg_id": "REG-TS-55412",
    "specialty": "Internal Medicine",
    "in_network": true,
    "address": {
      "street": "14 Jubilee Hills Road",
      "city": "Hyderabad",
      "state": "Telangana",
      "postal_code": "500033",
      "country": "IN"
    }
  },
  "diagnoses": [
    {
      "sequence": 1,
      "code_system": "ICD-10",
      "code": "J06.9",
      "description": "Acute upper respiratory infection, unspecified"
    },
    {
      "sequence": 2,
      "code_system": "ICD-10",
      "code": "R50.9",
      "description": "Fever, unspecified"
    }
  ],
  "line_items": [
    {
      "line_number": 1,
      "service_code_system": "CPT",
      "service_code": "99213",
      "description": "Office outpatient visit, established patient",
      "quantity": 1,
      "unit_charge": 1200.00,
      "total_charge": 1200.00,
      "diagnosis_pointers": [1, 2],
      "adjudication": {
        "allowed_amount": 1100.00,
        "deductible_applied": 500.00,
        "copay_applied": 60.00,
        "plan_paid": 540.00,
        "patient_responsibility": 660.00,
        "adjustment_reason_codes": ["CO-45"]
      }
    },
    {
      "line_number": 2,
      "service_code_system": "CPT",
      "service_code": "87880",
      "description": "Infectious agent antigen detection; Streptococcus, group A",
      "quantity": 1,
      "unit_charge": 950.00,
      "total_charge": 950.00,
      "diagnosis_pointers": [1],
      "adjudication": {
        "allowed_amount": 950.00,
        "deductible_applied": 0.00,
        "copay_applied": 95.00,
        "plan_paid": 855.00,
        "patient_responsibility": 95.00,
        "adjustment_reason_codes": []
      }
    }
  ],
  "totals": {
    "total_billed": 2150.00,
    "total_allowed": 2050.00,
    "total_plan_paid": 1395.00,
    "total_patient_responsibility": 755.00
  }
}

all the fields should be validated against the respective tables in the database. If any field is invalid, it should be marked as invalid in the final report. The final report should be generated in JSON format with all the valid and invalid fields clearly indicated.