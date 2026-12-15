"""Command-line entry point: `python -m claims.validate_cli [folder]`.

Reads the claims folder, checks the claims, validates them against the reference database
and saves and prints the report. Folder choice: the command-line argument, else
`input-folder` from .env, else `documents/claims_intake`.
"""

import argparse
import sys
from pathlib import Path

from claims.config import (
    ConfigError,
    load_input_folder,
    load_reference_db,
    load_reports_folder,
    load_settings,
)
from claims.llm import build_extractor
from claims.reference_db import ReferenceDbError, check_schema, connect
from claims.validation_graph import build_validation_graph

DEFAULT_FOLDER = Path("documents") / "claims_intake"


def main(argv: list[str] | None = None) -> int:
    """Run validation on a claims folder. Returns the exit code."""
    parser = argparse.ArgumentParser(
        description="Validate Markdown claim files against the reference database."
    )
    parser.add_argument(
        "folder",
        nargs="?",
        help=(
            "folder with .md claim files (default: 'input-folder' from .env, "
            f"else {DEFAULT_FOLDER.as_posix()})"
        ),
    )
    args = parser.parse_args(argv)
    folder = Path(args.folder) if args.folder else (load_input_folder() or DEFAULT_FOLDER)

    if not folder.is_dir():
        print(f"Error: folder not found: {folder}", file=sys.stderr)
        return 1
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    database = load_reference_db()
    try:
        conn = connect(database)
        check_schema(conn)
    except ReferenceDbError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 3

    try:
        extract = build_extractor(settings.model, settings.api_key)
        graph = build_validation_graph(extract, conn, load_reports_folder(), str(database))
        graph.invoke({"folder": str(folder)})
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
