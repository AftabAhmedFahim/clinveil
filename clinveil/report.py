"""Formatting and accounting helpers for ClinVeil pipeline run reports."""

from collections import Counter

from clinveil.config import FLAG_STOP_BEFORE_START, FLAG_UNMAPPED_DRUG
from clinveil.validate import FileStats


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
    if unmapped_descriptions:
        rows.append((FLAG_UNMAPPED_DRUG, "medications.csv", sum(unmapped_descriptions.values())))
    return rows


def format_run_summary(
    all_stats: list[FileStats],
    unmapped_descriptions: Counter[str],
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
            lines.append(f"  {s.file:<18} {reason:<22} {count:>10,}")
            any_detail = True
        for flag, count in sorted(s.flags.items()):
            note = "kept, stop_date cleared" if flag == FLAG_STOP_BEFORE_START else "kept, flagged"
            lines.append(f"  {s.file:<18} {flag:<22} {count:>10,} ({note})")
            any_detail = True
    if not any_detail:
        lines.append("  (none)")

    if unmapped_descriptions:
        lines.append(f"\nUnmapped medication descriptions ({len(unmapped_descriptions)} unique):")
        for desc, count in unmapped_descriptions.most_common():
            lines.append(f"  {count:>6,}  {desc}")
    else:
        lines.append("\nUnmapped medication descriptions: 0")

    return "\n".join(lines)
