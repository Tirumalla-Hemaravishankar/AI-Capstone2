# Agent Contracts

## Intake Agent (`src/claims/agents/intake_agent.py`)

```python
Extractor = Callable[[str], ClaimExtraction]  # nested, values as written (data-model.md)


def run_intake(folder: Path, extract: Extractor) -> IntakeResponse: ...
```

- Reads every `*.md` file directly in `folder` (no subfolders), sorted by name.
- Calls `extract(markdown_text)` once per non-empty file.
- Validates each extraction and builds a nested `ClaimRecord` with `intake` filled and adjudication and payment fields set to `None`.
- Raises `FileNotFoundError` if `folder` does not exist or is not a directory.
- Never raises for a single bad file: the error becomes an invalid record.

## Output Agent (`src/claims/agents/output_agent.py`)

```python
def run_output(response: IntakeResponse, write: Callable[[str], None] = print) -> str: ...
```

- Formats each claim as indented JSON with a header line, then the summary line (see `cli.md`).
- Calls `write` with the full text and returns the same text (for tests).

## Extractor factory (`src/claims/llm.py`)

```python
def build_extractor(model: str, api_key: str) -> Extractor: ...
```

- Uses `ChatGroq(model=model, api_key=api_key, temperature=0)` and `with_structured_output(ClaimExtraction, method="json_schema")`.
- The only module that imports LangChain model classes.

## Graph (`src/claims/graph.py`)

```python
def build_graph(extract: Extractor, write: Callable[[str], None] = print) -> CompiledStateGraph: ...
```

- Nodes: `intake` (calls `run_intake`) and `output` (calls `run_output`).
- Edges: `START -> intake -> output -> END`.
- Invoked with `{"folder": "<path>"}`; final state contains `intake_response` and `printed`.
