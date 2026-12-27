"""Command-line interface for ClinVeil."""

import argparse
import sys
from pathlib import Path
from typing import Sequence

from clinveil.config import DEFAULT_OUT_DIR
from clinveil.queries import get_research_question_result
from clinveil.report import (
    format_bad_inputs_report,
    format_run_summary,
    run_bad_inputs,
    save_bad_inputs_report,
)
from clinveil.store import run_pipeline

SERVE_HOST = "127.0.0.1"
SERVE_PORT = 8000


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
    run_parser.add_argument(
        "--no-shift",
        action="store_true",
        help="Skip patient date shifting (dates on disk will remain unshifted).",
    )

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

    if args.command == "run":
        try:
            result = run_pipeline(
                data_dir=args.data,
                out_dir=args.out,
                shift=not args.no_shift,
            )
        except (FileNotFoundError, PermissionError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(
            format_run_summary(
                result.stats,
                result.unmapped_descriptions,
                shifted=result.shifted,
                date_shift_matched=result.date_shift_matched,
            )
        )
        print(f"\nClean store written to: {result.db_path}")
        return 0

    if args.command == "answer":
        try:
            result = get_research_question_result(args.out)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if result["status"] == "ok":
            print(result["count"])
            return 0
        print(result["reason"], file=sys.stderr)
        return 1

    if args.command == "break":
        report = run_bad_inputs()
        report_path = save_bad_inputs_report(report, args.out)
        print(format_bad_inputs_report(report))
        print(f"\nReport saved to: {report_path}")
        return 0 if report["all_passed"] else 1

    if args.command == "serve":
        import uvicorn

        from clinveil.api import create_app

        uvicorn.run(create_app(args.out), host=SERVE_HOST, port=SERVE_PORT)
        return 0

    print(f"Command '{args.command}' is not implemented yet.", file=sys.stderr)
    return 1
