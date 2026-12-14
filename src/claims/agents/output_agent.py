"""Output Agent: prints the Intake Agent's response as readable JSON with a summary."""

import json
from collections.abc import Callable

from claims.models import IntakeResponse


def format_response(response: IntakeResponse) -> str:
    """Return each claim as a header plus indented JSON, followed by the summary line."""
    blocks = [
        f"=== {claim.intake.source_file} ({claim.intake.status}) ===\n"
        + json.dumps(claim.model_dump(mode="json"), indent=2, ensure_ascii=False)
        for claim in response.claims
    ]
    blocks.append(
        f"Summary: {response.files_read} files, {response.valid_count} valid, "
        f"{response.invalid_count} invalid"
    )
    return "\n\n".join(blocks)


def run_output(response: IntakeResponse, write: Callable[[str], None] = print) -> str:
    """Write the formatted response once and return the same text."""
    text = format_response(response)
    write(text)
    return text
