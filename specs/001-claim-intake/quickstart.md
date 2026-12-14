# Quickstart: Claim Intake Agents

## 1. Install

```bash
uv sync            # installs langchain, langchain-groq, langgraph, python-dotenv, pytest, ruff
```

## 2. Configure

`.env` in the repository root (already present, never committed):

```text
model=<model name, for example a Claude model id>
groq-api-key=<your Groq API key>
input-folder='C:\Users\<user>\Documents\claims_intake'
```

The model (for example `openai/gpt-oss-120b`) must be one that Groq serves. A `base-url` line, if present, is ignored and can be removed.

## 3. Run

```bash
uv run python -m claims.cli                      # reads the claims folder from .env (Documents\claims_intake), else documents/claims_intake
uv run python -m claims.cli path/to/other/folder  # optional override
```

Expected: one JSON block per `.md` file, then `Summary: N files, X valid, Y invalid`.

## 4. Test and lint

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Tests use a fake extractor and do not need the API key or network access.

## 5. Verify the edge cases by hand

- Empty folder: `Summary: 0 files, 0 valid, 0 invalid`, exit code 0.
- Missing folder: `Error: folder not found: ...`, exit code 1.
- Every claim prints in the nested schema with an `intake` block first; `status`, every `adjudication` and the totals other than `total_billed` are `null`.
- A sample file without a patient ID shows `intake.status: invalid` and `patient.patient_id: missing`.
- A sample file with bad optional values shows one problem per bad field with its full path, for example `diagnoses[1].code: 12345 is not a valid ICD-10 code` and `patient.date_of_birth: after service_date_start`.
- A sample file whose total billed is not the sum of its line totals shows a `totals.total_billed` problem naming both amounts.
