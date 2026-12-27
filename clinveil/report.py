"""Formatting, accounting, and bad-input scenario reporting helpers."""

import json
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from clinveil.config import (
    DEFAULT_DB_NAME,
    FLAG_STOP_BEFORE_START,
    FLAG_UNMAPPED_DRUG,
    NORMALIZATION_RULES,
    REASON_INVALID_DATE,
    REASON_UNKNOWN_PATIENT,
    REASON_UNKNOWN_UNIT,
    RULE_NOTES,
)
from clinveil.validate import FileStats

BAD_INPUTS_FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "bad_inputs"
BAD_INPUTS_REPORT_NAME = "bad_inputs.json"
MAX_UNMAPPED_LISTED = 20

def build_run_report_rows(
    all_stats: list[FileStats],
    unmapped_descriptions: Counter[str],
) -> list[tuple[str, str, int]]:
    """Build `(rule, file, rows_affected)` rows for the `run_report` DuckDB table."""
    rows: list[tuple[str, str, int]] = []
    for stats in all_stats:
        stats.check_totals()
        rows.append(("rows_read", stats.file, stats.rows_read))
        rows.append(("rows_kept", stats.file, stats.rows_kept))
        for reason, count in sorted(stats.reasons.items()):
            rows.append((reason, stats.file, count))
        for flag, count in sorted(stats.flags.items()):
            rows.append((flag, stats.file, count))
        for rule in NORMALIZATION_RULES[stats.file]:
            rows.append((rule, stats.file, stats.changes[rule]))
    if unmapped_descriptions:
        rows.append((FLAG_UNMAPPED_DRUG, "medications.csv", sum(unmapped_descriptions.values())))
    return rows


def format_run_summary(
    all_stats: list[FileStats],
    unmapped_descriptions: Counter[str],
    shifted: bool = False,
    date_shift_matched: bool | None = None,
) -> str:
    """Render a plain-text summary of rows read, kept, rejected, and removed."""
    lines = ["ClinVeil pipeline run summary", "=" * 60]
    header = f"{'File':<18} {'Read':>10} {'Kept':>10} {'Rejected':>10} {'Removed':>10}"
    lines.append(header)
    lines.append("-" * len(header))

    total_read = total_kept = total_rej = total_rem = 0
    for s in all_stats:
        s.check_totals()
        lines.append(
            f"{s.file:<18} {s.rows_read:>10,} {s.rows_kept:>10,} "
            f"{s.rows_rejected:>10,} {s.rows_removed:>10,}"
        )
        total_read += s.rows_read
        total_kept += s.rows_kept
        total_rej += s.rows_rejected
        total_rem += s.rows_removed

    lines.append("-" * len(header))
    lines.append(
        f"{'TOTAL':<18} {total_read:>10,} {total_kept:>10,} "
        f"{total_rej:>10,} {total_rem:>10,}"
    )

    lines.append("\nBreakdown by reason / flag:")
    any_detail = False
    for s in all_stats:
        for reason, count in sorted(s.reasons.items()):
            lines.append(f"  {s.file:<18} {reason:<22} {count:>10,} ({RULE_NOTES[reason]})")
            any_detail = True
        for flag, count in sorted(s.flags.items()):
            lines.append(f"  {s.file:<18} {flag:<22} {count:>10,} (kept: {RULE_NOTES[flag]})")
            any_detail = True
    if not any_detail:
        lines.append("  (none)")

    lines.append("\nRows changed by each normalization rule (rows are kept):")
    for s in all_stats:
        for rule in NORMALIZATION_RULES[s.file]:
            lines.append(f"  {s.file:<18} {rule:<22} {s.changes[rule]:>10,} ({RULE_NOTES[rule]})")

    if shifted:
        status = "passed (answers match)" if date_shift_matched else "FAILED"
        lines.append(f"\nDate shifting: enabled — pre/post-shift answer check {status}")
    else:
        lines.append("\nDate shifting: skipped (--no-shift)")

    if unmapped_descriptions:
        lines.append(f"\nUnmapped medication descriptions ({len(unmapped_descriptions)} unique):")
        for desc, count in unmapped_descriptions.most_common(MAX_UNMAPPED_LISTED):
            lines.append(f"  {count:>6,}  {desc}")
        hidden = len(unmapped_descriptions) - MAX_UNMAPPED_LISTED
        if hidden > 0:
            lines.append(f"  ... and {hidden:,} more")
    else:
        lines.append("Unmapped medication descriptions: 0")

    return "\n".join(lines)


def run_bad_inputs(fixture_dir: Path | None = None) -> dict[str, Any]:
    """Run all five bad-input safety scenarios against made-up fixtures.

    Executes strictly in a temporary directory and returns aggregate outcomes
    only (never raw patient values).
    """
    from clinveil.queries import query_patient_count
    from clinveil.store import run_pipeline

    source_dir = fixture_dir or BAD_INPUTS_FIXTURE_DIR
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "build"
        result = run_pipeline(
            data_dir=source_dir,
            out_dir=out_dir,
            run_date=date(2026, 12, 27),
            shift=True,
        )
        stats = {s.file: s for s in result.stats}

        con = duckdb.connect(str(out_dir / DEFAULT_DB_NAME), read_only=True)
        try:
            med_stop_cleared = con.execute(
                "SELECT COUNT(*) FROM medications WHERE stop_date IS NULL"
            ).fetchone()[0]
        finally:
            con.close()

        narrow_resp = query_patient_count(out_dir, diagnosis_code="44054006")

    unknown_unit_cnt = stats["observations.csv"].reasons[REASON_UNKNOWN_UNIT]
    invalid_date_cnt = stats["observations.csv"].reasons[REASON_INVALID_DATE]
    unknown_patient_cnt = stats["conditions.csv"].reasons[REASON_UNKNOWN_PATIENT]
    sbs_flag_cnt = stats["medications.csv"].flags[FLAG_STOP_BEFORE_START]
    sbs_kept = stats["medications.csv"].rows_kept

    scenarios: list[dict[str, Any]] = [
        {
            "id": "unknown_unit",
            "title": "HbA1c in an unknown unit",
            "expected": "rejected (unknown_unit)",
            "actual": f"rejected {unknown_unit_cnt} row(s) with reason unknown_unit",
            "passed": unknown_unit_cnt == 1,
        },
        {
            "id": "impossible_date",
            "title": "Impossible date (2026-02-30)",
            "expected": "rejected (invalid_date)",
            "actual": f"rejected {invalid_date_cnt} row(s) with reason invalid_date",
            "passed": invalid_date_cnt == 1,
        },
        {
            "id": "unknown_patient",
            "title": "Record for an unknown patient",
            "expected": "rejected (unknown_patient)",
            "actual": f"rejected {unknown_patient_cnt} row(s) with reason unknown_patient",
            "passed": unknown_patient_cnt == 1,
        },
        {
            "id": "single_patient_query",
            "title": "Query narrow enough to isolate one patient",
            "expected": "refused with no count",
            "actual": (
                f"{narrow_resp['status']}: {narrow_resp['reason']}"
                if narrow_resp.get("status") == "refused"
                else f"ALLOWED ({narrow_resp.get('count')})"
            ),
            "passed": narrow_resp.get("status") == "refused" and "count" not in narrow_resp,
        },
        {
            "id": "stop_before_start",
            "title": "STOP earlier than START",
            "expected": "kept with stop_date=NULL and flagged (stop_before_start)",
            "actual": f"kept {sbs_kept} row(s), stop_date=NULL on {med_stop_cleared}, flagged {sbs_flag_cnt}",
            "passed": sbs_kept == 1 and med_stop_cleared == 1 and sbs_flag_cnt == 1,
        },
    ]

    all_passed = all(item["passed"] for item in scenarios)
    return {"status": "ok", "has_report": True, "all_passed": all_passed, "scenarios": scenarios}


def save_bad_inputs_report(report: dict[str, Any], out_dir: Path) -> Path:
    """Save the aggregate bad-input scenario report under `out_dir`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / BAD_INPUTS_REPORT_NAME
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


def load_bad_inputs_report(out_dir: Path) -> dict[str, Any]:
    """Load the saved bad-inputs report, or return a helpful not_run response."""
    path = out_dir / BAD_INPUTS_REPORT_NAME
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("status", "ok")
        data.setdefault("has_report", True)
        return data
    return {
        "status": "not_run",
        "has_report": False,
        "all_passed": None,
        "scenarios": [],
        "message": (
            "Bad-input scenarios have not been run yet. "
            "Run `python -m clinveil break --out build` to generate this report."
        ),
    }


def format_bad_inputs_report(report: dict[str, Any]) -> str:
    """Format bad-input scenario results as plain text."""
    lines = ["ClinVeil bad-input safety scenarios", "=" * 60]
    for item in report["scenarios"]:
        badge = "PASS" if item["passed"] else "FAIL"
        lines.append(f"[{badge}] {item['title']}")
        lines.append(f"       expected: {item['expected']}")
        lines.append(f"       actual:   {item['actual']}")
    passed = sum(1 for item in report["scenarios"] if item["passed"])
    total = len(report["scenarios"])
    lines.append("-" * 60)
    lines.append(f"Result: {passed}/{total} scenarios passed")
    return "\n".join(lines)
