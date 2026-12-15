# Health Claims Agent Constitution

## Core Principles

### I. Simplicity First
Keep every design and implementation as simple as possible. Build only what the current feature needs (YAGNI). Prefer plain functions and small modules over layers of abstraction. Any added complexity must be justified in the plan.

### II. Three-Stage Claim Pipeline
The application is an agentic system for the health insurance claim process with three stages: claim intake, claim adjudication, and claim payment. Each stage is its own agent with a clear input and output. Agents hand off structured data (not free text) to the next stage, and each agent can be run and tested on its own.

### III. Minimal Frameworks, No Web App
Use the Python standard library plus the minimum direct dependencies needed. LangChain (with the Groq integration) and LangGraph are the approved AI frameworks; keep their use confined to a thin layer (the model wrapper and the graph wiring) so agent logic stays plain Python and testable without them. Do not add other agent frameworks, web frameworks, or any web UI or HTTP server. The application is a command line tool (`src/claims/cli.py`) that reads input and writes output to the terminal or files. The model name and Groq API key come from `.env`.

### IV. Basic Tests for Every Feature (NON-NEGOTIABLE)
Every feature ships with basic automated tests in the same change: at least one happy-path test and one failure or edge-case test. Tests must run offline and quickly, so LLM or external calls are stubbed. A feature is not done until its tests pass.

### V. Code Quality
Code must be readable and consistent. Use type hints, short functions with a single purpose, clear names, and docstrings on public functions. A linter and formatter (for example, ruff) must pass cleanly before a change is merged. No dead code, no commented-out code.

### VI. Safe Handling of Data
Use only synthetic or sample claim data in the repo, tests, and examples. Never commit real member data or PHI. Keep secrets (such as API keys in `.env`) out of version control. Adjudication and payment decisions must be explainable: each decision records the rule or reason behind it.

## Additional Constraints

- Language: Python 3.
- Interface: CLI only. Input and output as JSON or plain text files.
- Storage: local files only unless a feature explicitly requires more.
- Payment stage produces a payment record or instruction only. It does not connect to real payment systems.
- Any compliance or regulatory wording in docs is draft language and not an attestation of record.

## Development Workflow

1. Specify, plan, and break the feature into tasks (Spec Kit flow).
2. Implement with tests alongside the code.
3. Run the tests and the linter locally. Both must pass.
4. Open a pull request. Reviewers check the change against this constitution.

## Governance

This constitution supersedes other practices. Amendments must be made by editing this file, with a version bump and a short note on what changed and why. Pull requests and reviews must confirm compliance, and any deviation must be justified in the plan under complexity notes.

**Version**: 1.1.0 | **Ratified**: 2026-12-14 | **Last Amended**: 2026-12-14

Amendment 1.1.0: Principle III changed from "No Framework" to "Minimal Frameworks" to allow LangChain, LangGraph and Groq, as requested for the claim intake plan.
