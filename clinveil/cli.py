"""Command-line interface for ClinVeil.

Phase 0 stub: defines all planned commands without business logic.
"""

import argparse
import sys
from pathlib import Path
from typing import Sequence

from clinveil.config import DEFAULT_OUT_DIR


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="python -m clinveil",
        description="ClinVeil: clean, de-identified clinical data pipeline and query API.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Ingest, clean, de-identify, and store CSVs.")
    run_parser.add_argument("--data", type=Path, required=True, help="Folder containing input CSV files.")
    run_parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output folder (default: build).")
    run_parser.add_argument("--no-shift", action="store_true", help="Skip patient date shifting.")

    answer_parser = subparsers.add_parser("answer", help="Print the research question answer.")
    answer_parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output folder (default: build).")

    break_parser = subparsers.add_parser("break", help="Run the bad-input safety scenarios.")
    break_parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output folder (default: build).")

    serve_parser = subparsers.add_parser("serve", help="Start the FastAPI server and dashboard.")
    serve_parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Output folder (default: build).")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch to the requested subcommand."""
    args = build_parser().parse_args(argv)
    print(f"Command '{args.command}' is not implemented yet (Phase 0 stub).", file=sys.stderr)
    return 1
