# AI-Capstone2
Second batch of Capstone project

# Install spec-kit
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@vX.Y.Z

# Initialize the project
specify init <PROJECT_NAME> --integration claude

# Run this comman periodically to learn whether a newer spec-kit release is available
specify self check

# Identy bug and fix a bug
specify extension add bug

In agent chat, use the same slug for each step:

/speckit-bug-assess "symptom" slug=login
/speckit-bug-fix slug=login
/speckit-bug-test slug=login



# Claim intake

Two agents connected with LangGraph: the Intake Agent reads Markdown claim files and converts them to validated JSON records, and the Output Agent prints them with a summary.

## Install

```bash
uv sync
```

## Configure

Add these keys to `.env` in the repository root (never commit this file):

```text
model=<model name, for example openai/gpt-oss-120b>
groq-api-key=<your Groq API key>
input-folder='<optional: default claims folder, for example C:\path\to\claims_intake>'
```

The model is served by Groq, so it must be a model Groq offers. A `base-url` line is no longer used and is ignored.

The `.env` file is read from the repository root, so the command works from any directory. If there is no `.env` there, a `.env` in the current directory is used. Any setting missing from `.env` can instead come from the environment variables `CLAIMS_MODEL` and `GROQ_API_KEY`.

## Run

```bash
uv run python -m claims.cli                       # reads input-folder from .env, else documents/claims_intake
uv run python -m claims.cli path/to/other/folder  # any other folder
```

Exit codes: 0 run completed, 1 folder not found, 2 missing setting in `.env`.

## Output

Each claim prints in the nested claim schema (claim, `patient` with `policy`, `provider` with `address`, `diagnoses`, `line_items`, `totals`), with an `intake` block first that holds the source file, `valid` or `invalid`, and the list of problems. Claim `status`, each line's `adjudication` and the totals other than `total_billed` are `null` until the claim adjudication and payment agents exist. The rules each field is checked against are in the [Field Validation Rules table](specs/001-claim-intake/spec.md#field-validation-rules).

## Reference validation

Feature 002 checks each claim's patient, provider and policy details against the SQLite tables `patientDetails`, `providerDetails` and `policyDetails`, then saves a JSON report.

Optional `.env` keys: `reference-db` (default `data/reference.db`) and `reports-folder` (default `reports`). The environment variables `CLAIMS_REFERENCE_DB` and `CLAIMS_REPORTS_FOLDER` work too.

```bash
uv run python -m claims.seed_reference            # create the synthetic demo database (--force to overwrite)
uv run python -m claims.validate_cli [folder]     # validate a claims folder and save the report
```

Exit codes: 0 report saved, 1 folder not found, 2 missing setting in `.env`, 3 reference database problem (no report written).

The report file holds claim and reference values. Here they are synthetic only, and `data/*.db` and `reports/` are git-ignored. The extraction step sends claim text to Groq, so run it only on files you know are synthetic.

## Test and lint

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Tests use a fake extractor and need no API key or network. All claim files in this repository are synthetic.
