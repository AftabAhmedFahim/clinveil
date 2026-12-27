"""Count-only query layer enforcing the minimum-count rule."""

from pathlib import Path
from typing import Any

import duckdb

from clinveil.config import DEFAULT_DB_NAME, MIN_ALLOWED_COUNT

REFUSAL_REASON = "Count suppressed because fewer than 10 patients matched."

DIABETES_SNOMED = "44054006"
HBA1C_LOINC = "4548-4"
HBA1C_THRESHOLD = 5.7
MIN_AGE = 18
METFORMIN_INGREDIENT = "metformin"

_RESEARCH_QUESTION_SQL = """
WITH first_metformin AS (
    SELECT
        pid,
        MIN(start_date) AS first_date
    FROM medication_ingredients
    WHERE ingredient = ?
    GROUP BY pid
),
eligible_age AS (
    SELECT DISTINCT
        fm.pid,
        fm.first_date
    FROM first_metformin fm
    INNER JOIN medication_ingredients mi
        ON mi.pid = fm.pid
       AND mi.ingredient = ?
       AND mi.start_date = fm.first_date
    WHERE mi.age_at_start >= ?
),
with_diabetes AS (
    SELECT DISTINCT
        ea.pid,
        ea.first_date
    FROM eligible_age ea
    INNER JOIN conditions c
        ON c.pid = ea.pid
       AND c.code = ?
)
SELECT COUNT(DISTINCT wd.pid)
FROM with_diabetes wd
INNER JOIN observations o
    ON o.pid = wd.pid
   AND o.code = ?
   AND o.value_num > ?
   AND o.obs_date > wd.first_date
"""


def apply_min_count(count: int) -> dict[str, Any]:
    """Enforce the minimum-count rule on every query result.

    Counts below MIN_ALLOWED_COUNT (including 0) are refused with the exact
    same message and no number.
    """
    if count < MIN_ALLOWED_COUNT:
        return {"status": "refused", "reason": REFUSAL_REASON}
    return {"status": "ok", "count": int(count)}


def count_research_question(con: duckdb.DuckDBPyConnection) -> int:
    """Return the raw distinct-patient count for the hackathon research question.

    Internal helper only; callers returning results externally MUST pass the
    value through `apply_min_count`.
    """
    row = con.execute(
        _RESEARCH_QUESTION_SQL,
        [
            METFORMIN_INGREDIENT,
            METFORMIN_INGREDIENT,
            MIN_AGE,
            DIABETES_SNOMED,
            HBA1C_LOINC,
            HBA1C_THRESHOLD,
        ],
    ).fetchone()
    return int(row[0]) if row is not None else 0


def get_research_question_result(out_dir: Path) -> dict[str, Any]:
    """Query the clean store and return the minimum-count-guarded answer."""
    db_path = out_dir / DEFAULT_DB_NAME
    if not db_path.is_file():
        raise FileNotFoundError(f"Clean store not found: {db_path}")
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        raw_count = count_research_question(con)
    finally:
        con.close()
    return apply_min_count(raw_count)
