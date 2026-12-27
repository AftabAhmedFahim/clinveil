"""Streaming CSV ingestion that reads all columns as text and stays in memory.

Never prints or logs raw row values.
"""

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from clinveil.config import REQUIRED_COLUMNS


@dataclass(frozen=True)
class CsvRow:
    """One ingested row containing only the allowlisted columns (or None if malformed)."""

    row_number: int
    malformed: bool
    duplicate: bool
    values: dict[str, str] | None


def _row_digest(fields: list[str]) -> bytes:
    """Compute a collision-free length-prefixed BLAKE2b digest of all source columns."""
    h = hashlib.blake2b(digest_size=16)
    for field in fields:
        encoded = field.encode("utf-8")
        h.update(f"{len(encoded)}:".encode("ascii"))
        h.update(encoded)
        h.update(b"\x00")
    return h.digest()


def _parse_line(line: str) -> list[str] | None:
    """Parse one physical line on its own, or return None if its quoting is broken.

    Each line is parsed separately so that an unclosed quote cannot swallow the
    lines after it.
    """
    try:
        return next(csv.reader([line.rstrip("\r\n")], strict=True), [])
    except csv.Error:
        return None


def validate_headers(header: list[str], file_name: str) -> dict[str, int]:
    """Ensure all required columns are present and return their column indices."""
    required = REQUIRED_COLUMNS[file_name]
    index_map = {col: idx for idx, col in enumerate(header)}
    missing = [col for col in required if col not in index_map]
    if missing:
        missing_list = ", ".join(missing)
        raise ValueError(f"{file_name}: missing required column(s): {missing_list}")
    return {col: index_map[col] for col in required}


def iter_csv_rows(data_dir: Path, file_name: str) -> Iterator[CsvRow]:
    """Yield allowlisted text rows from `data_dir / file_name`.

    - All values are read as plain text (`csv.reader`).
    - Exact duplicate rows across ALL source columns are flagged `duplicate=True`.
    - One line is one row. Lines with an unclosed quote or the wrong column count
      are flagged `malformed=True`, so a quoted value cannot span lines.
    - A UTF-8 byte order mark (added by Excel) is skipped.
    - `row_number` is the 1-indexed file line number (header is line 1, first row is 2).
    """
    path = data_dir / file_name
    if not path.is_file():
        raise FileNotFoundError(f"Required input file not found: {file_name}")

    seen_digests: set[bytes] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        header = _parse_line(handle.readline())
        if not header:
            raise ValueError(f"{file_name}: missing or unreadable header row")

        expected_cols = len(header)
        allow_indices = validate_headers(header, file_name)

        for line_num, line in enumerate(handle, start=2):
            raw_row = _parse_line(line)
            if raw_row is None or len(raw_row) != expected_cols:
                yield CsvRow(row_number=line_num, malformed=True, duplicate=False, values=None)
                continue

            digest = _row_digest(raw_row)
            if digest in seen_digests:
                yield CsvRow(row_number=line_num, malformed=False, duplicate=True, values=None)
                continue
            seen_digests.add(digest)

            allowlisted = {col: raw_row[idx] for col, idx in allow_indices.items()}
            yield CsvRow(row_number=line_num, malformed=False, duplicate=False, values=allowlisted)
