"""Intake Agent: reads Markdown claim files from a folder and returns validated claim records.

The agent is plain Python. The field extractor (normally an LLM) is passed in, so the agent
can be tested offline with a fake extractor. Claim contents are never logged.
"""

import logging
from collections.abc import Callable
from pathlib import Path

from claims.models import ClaimExtraction, ClaimRecord, IntakeResponse
from claims.validation import invalid_record, validate_extraction

Extractor = Callable[[str], ClaimExtraction]

logger = logging.getLogger(__name__)


def find_claim_files(folder: Path) -> list[Path]:
    """Return `.md` files directly in `folder`, sorted, skipping names starting `.` or `~`."""
    return sorted(
        (
            path
            for path in folder.iterdir()
            if path.is_file()
            and path.suffix.lower() == ".md"
            and not path.name.startswith((".", "~"))
        ),
        key=lambda path: path.name,
    )


def process_file(path: Path, extract: Extractor) -> ClaimRecord:
    """Turn one claim file into a ClaimRecord. Never raises for a bad file."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return invalid_record(path.name, f"file could not be read: {type(exc).__name__}")
    if not text.strip():
        return invalid_record(path.name, "file is empty")
    try:
        extraction = extract(text)
    except Exception as exc:  # one bad file must not stop the run
        logger.warning("Extraction failed for %s: %s", path.name, type(exc).__name__)
        return invalid_record(path.name, f"extraction failed: {type(exc).__name__}")
    return validate_extraction(extraction, path.name)


def run_intake(folder: Path, extract: Extractor) -> IntakeResponse:
    """Read every claim file in `folder` and return an IntakeResponse."""
    if not folder.is_dir():
        raise FileNotFoundError(f"folder not found: {folder}")
    claims = [process_file(path, extract) for path in find_claim_files(folder)]
    valid = sum(1 for claim in claims if claim.intake.status == "valid")
    return IntakeResponse(
        folder=str(folder),
        claims=claims,
        files_read=len(claims),
        valid_count=valid,
        invalid_count=len(claims) - valid,
    )
