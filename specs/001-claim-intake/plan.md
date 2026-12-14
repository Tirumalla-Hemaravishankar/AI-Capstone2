# Implementation Plan: Claim Intake Agents

**Branch**: `001-claim-intake` | **Date**: 2026-12-14 (revised for the nested claim schema and the named claims folder, spec FR-001 revision 2026-12-14) | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-claim-intake/spec.md`

## Summary

Build two agents connected in a LangGraph graph. The **Intake Agent** reads every `.md` claim file in a folder, uses an LLM (through LangChain structured output) to extract the claim fields, then validates the result in plain Python and returns an Intake Response. The **Output Agent** receives that response from the graph state and prints each claim as indented JSON plus a summary. The model name and Groq API key come from `.env`; the model is served by Groq. A single CLI command runs the graph.

**Revision 2026-12-14 (FR-012)**: Validation is extended so every field that has a value is checked, using the spec's Field Validation Rules table. The change is limited to `validation.py` and `tests/test_validation.py`, plus new sample files. No new dependencies, no change to the LLM prompt, the models, the graph or the CLI. Checks use the standard library (`re`, `datetime`) only.

**Revision 2026-12-14 (nested claim schema)**: The Claim Record becomes the nested schema from the spec (claim, `patient` with `policy`, `provider` with `address`, `diagnoses`, `line_items`, `totals`) plus a top-level `intake` object (`source_file`, `status`, `problems`). The LLM extracts only the fields intake owns, into a nested `ClaimExtraction` whose values are kept as written; validation then normalizes and checks them against the spec's Field Validation Rules table, with full field paths in problems, and adds the two money checks. Adjudication and payment fields (`status`, `line_items[].adjudication`, totals other than `total_billed`) are always `null` from intake. Plain parsers and patterns move to a new `rules.py` so `validation.py` stays readable. The graph, CLI and folder handling do not change. Sample claims and tests are rewritten for the new schema. Still no new dependencies (research.md section 9).

**Revision 2026-12-14 (claims folder, FR-001)**: The spec now names `C:\Users\prakash.patil\Documents\claims_intake` as the claims folder. This is already met by Phase 9: `cli.py` uses the command-line folder, else `input-folder` from the git-ignored `.env` (set to that path on the user's machine), else `documents/claims_intake`. No code change. The only open work is the live check on that folder (tasks T061) and finishing the live check on the project samples (T060).

## Technical Context

**Language/Version**: Python 3.11+ (local machine has 3.13)

**Primary Dependencies**: `langchain` and `langchain-groq` (`ChatGroq` for the Groq-hosted model, with structured output), `langgraph` (graph that connects the two agents), `python-dotenv` (reads `.env`). Pydantic comes with LangChain and is used for the data models.

**Storage**: None. Reads `.md` files from `C:\Users\prakash.patil\Documents\claims_intake` by default (set as `input-folder` in the local `.env`; fallback `documents/claims_intake`); output goes to stdout.

**Testing**: `pytest`. The LLM is replaced by a fake extractor function, so tests run offline. Future-date checks take `today` as an argument so tests do not depend on the run date.

**Target Platform**: Local command line on Windows, macOS or Linux.

**Project Type**: CLI application (single project).

**Performance Goals**: 10 claim files processed and printed in under 1 minute (SC-004). Files are processed one at a time; no concurrency needed at this size.

**Constraints**: Intake never fills adjudication or payment fields (spec Clarifications Q1). No web app. No real PHI; synthetic claims only. Claim contents are never written to logs. Groq API key read from `.env` (`groq-api-key`) only, never printed. Each `.md` file is read whole and becomes exactly one record; the input folder is read-only (no `.md` file is created, split or modified) (spec FR-002).

**Scale/Scope**: Tens of claim files per run. Two agents, one graph, one CLI command.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simple Agentic Pipeline | PASS | Two small agent modules, each with one input and one output, run in order by the graph. |
| II. Minimal Frameworks, No Web App | PASS | No web app. LangChain and LangGraph are the approved frameworks (constitution 1.1.1); framework code is limited to `llm.py` and `graph.py`. |
| III. Basic Tests for Every Feature | PASS | Unit tests per agent plus one graph test; LLM is faked. FR-012 adds at least one passing and one failing test per field rule (SC-006). |
| IV. Code Quality | PASS | Ruff lint and format, type hints, module docstrings. |
| V. Safe Handling of Claim Data | PASS | Synthetic sample files only; no claim data in logs; `.env` not committed (confirmed in `.gitignore`); validation problems recorded per claim. Field rules are plain code, not the LLM (Technical Constraints). |

**Post-design re-check**: Same result. The design keeps LangChain use to one place (`llm.py`) and LangGraph to one place (`graph.py`), so agents stay plain Python and testable without either. The nested-schema revision keeps this: no new dependency, LangChain still only in `llm.py`, intake still only does intake (adjudication and payment fields stay `null`, Principle I), and all field and money rules are plain code in `rules.py` and `validation.py`.

## Project Structure

### Documentation (this feature)

```text
specs/001-claim-intake/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── cli.md           # Command-line contract
│   └── agents.md        # Agent inputs/outputs and graph state
└── tasks.md             # Phase 2 output (/speckit-tasks, not created here)
```

### Source Code (repository root)

```text
pyproject.toml               # dependencies, ruff and pytest config
src/claims/
├── __init__.py
├── config.py                # load model and groq-api-key from .env
├── models.py                # nested ClaimExtraction (as written) and ClaimRecord (normalized) + IntakeResponse
├── llm.py                   # build the LangChain extractor (structured output)
├── rules.py                 # plain parsers and patterns: dates, amounts, IDs, ICD-10, CPT/HCPCS, ISO codes
├── validation.py            # builds the nested ClaimRecord: required fields, field rules, money checks
├── agents/
│   ├── __init__.py
│   ├── intake_agent.py      # Intake Agent: folder -> IntakeResponse
│   └── output_agent.py      # Output Agent: IntakeResponse -> printed text
├── graph.py                 # LangGraph: intake -> output -> END
└── cli.py                   # `python -m claims.cli [folder]` (default: input-folder in .env, else documents/claims_intake)

documents/claims_intake/     # synthetic sample claims (demo, and fallback default when .env has no input-folder)

tests/
├── fixtures/                # small .md files for tests
├── test_rules.py            # parsers and patterns
├── test_validation.py       # one pass + one fail case per field rule, money checks, null adjudication
├── test_intake_agent.py
├── test_output_agent.py
└── test_graph.py
```

**Structure Decision**: Single CLI project with a `src/` layout. Agents receive their dependencies (the extractor function, the print function) as arguments, so each agent can be tested alone and the graph only wires them together.

## Complexity Tracking

No violations. (The earlier LangChain/LangGraph exception was resolved by constitution amendment 1.1.0.)
