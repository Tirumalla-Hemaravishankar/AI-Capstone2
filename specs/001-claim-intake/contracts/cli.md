# CLI Contract: Claim Intake

## Command

```text
python -m claims.cli [folder]
```

| Argument | Required | Description |
|----------|----------|-------------|
| folder | no | Path to a folder containing `.md` claim files, absolute or relative. Default: the `input-folder` value in `.env` (or the `CLAIMS_INPUT_FOLDER` environment variable) if set, else `documents/claims_intake`. On the user's machine the default is `C:\Users\<user>\Documents\claims_intake` via `.env` (spec FR-001) |

## Output (stdout)

For each claim, in file-name order:

```text
=== claim_001.md (valid) ===
{
  "intake": {
    "source_file": "claim_001.md",
    "status": "valid",
    "problems": []
  },
  "claim_id": "CLM-2026-00001",
  "claim_type": "outpatient",
  "status": null,
  ...
  "patient": { "patient_id": "PAT-10492", ..., "policy": { ... } },
  "provider": { "provider_id": "PRV-5555", ..., "address": { ... } },
  "diagnoses": [ { "sequence": 1, "code_system": "ICD-10", "code": "J06.9", ... } ],
  "line_items": [ { "line_number": 1, "service_code": "99213", ..., "adjudication": null } ],
  "totals": {
    "total_billed": 2150.0,
    "total_allowed": null,
    "total_plan_paid": null,
    "total_patient_responsibility": null
  }
}
```

The header shows `intake.source_file` and `intake.status`. Every schema field is printed, with `null` for missing values and for the adjudication and payment fields intake does not fill.

Then a summary line:

```text
Summary: 3 files, 2 valid, 1 invalid
```

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Run completed (even if some claims are invalid or the folder has no `.md` files) |
| 1 | Folder missing or unreadable |
| 2 | Configuration error (`model` or `groq-api-key` missing from `.env`) |

## Errors (stderr)

- `Error: folder not found: <path>`
- `Error: missing '<key>' in .env` (the key name only, never a value)
