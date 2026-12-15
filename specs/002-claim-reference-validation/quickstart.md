# Quickstart: Claim Reference Validation and Report

Run all commands from the repository root. Feature 001 must be set up first (dependencies installed, `.env` with `model` and `groq-api-key`).

## 1. Configure `.env`

```text
model=<groq model name>
groq-api-key=<your Groq key>
input-folder=C:\Users\<user>\Documents\claims_intake
reference-db=data/reference.db
reports-folder=reports
```

`.env` is git-ignored. The last two keys are optional (these are the defaults).

## 2. Create the demo reference database

```text
uv run python -m claims.seed_reference
```

Creates `data/reference.db` with the `patientDetails`, `providerDetails` and `policyDetails` tables and synthetic rows. Skip this step if you already have a database with these tables (check the column names in data-model.md).

## 3. Put claim files in the claims folder

Use synthetic claim `.md` files only. Some of the demo claims should match the seeded rows and some should differ (a wrong date of birth, an unknown provider).

## 4. Run validation

```text
uv run python -m claims.validate_cli                 # folder from .env
uv run python -m claims.validate_cli path\to\folder  # explicit folder
```

Expected: the console summary (see contracts/cli.md) and a saved `reports/validation-report-<date>-<time>.json`.

## 5. Check the edge cases

- Empty folder: summary shows 0 claims, exit code 0, empty report saved.
- Missing folder: `Error: folder not found: <path>`, exit code 1.
- Missing database (set `reference-db` to a wrong path): `Error: reference database not found: <path>`, exit code 3, no report.
- Run twice: two report files, the first is not overwritten.

## 6. Tests and lint

```text
uv run pytest
uv run ruff format .
uv run ruff check .
```

Tests run offline: the model is faked, the database is in memory and reports go to a temporary folder.
