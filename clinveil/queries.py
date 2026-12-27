"""Count-only query layer enforcing the minimum-count rule.

Every patient count returned outside this module goes through `apply_min_count`.
All dynamic values are passed as SQL parameters; operator tokens are mapped
through a fixed allowlist dict.
"""

from pathlib import Path
from typing import Any, Literal

import duckdb

from clinveil.config import (
    DEFAULT_DB_NAME,
    FLAG_DATE_SHIFT_ENABLED,
    FLAG_DATE_SHIFT_MATCHED,
    FLAG_RULES,
    MIN_ALLOWED_COUNT,
    NORMALIZATION_RULES,
    REASON_DUPLICATE_ROW,
    RULE_NOTES,
)

REFUSAL_REASON = "Count suppressed because fewer than 10 patients matched."

DIABETES_SNOMED = "44054006"
HBA1C_LOINC = "4548-4"
HBA1C_THRESHOLD = 5.7
MIN_AGE = 18
METFORMIN_INGREDIENT = "metformin"

RESEARCH_QUESTION_TEXT = (
    "How many patients aged 18 or over when they started metformin, with type 2 "
    "diabetes, had at least one HbA1c above 5.7% after their first metformin date?"
)

LabOp = Literal[">", ">=", "<", "<=", "="]

_LAB_OPS: dict[str, str] = {
    ">": ">",
    ">=": ">=",
    "<": "<",
    "<=": "<=",
    "=": "=",
}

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


def _connect_readonly(out_dir: Path) -> duckdb.DuckDBPyConnection:
    """Open the clean DuckDB store in read-only mode."""
    db_path = out_dir / DEFAULT_DB_NAME
    if not db_path.is_file():
        raise FileNotFoundError("Clean store not found. Run the pipeline first.")
    return duckdb.connect(str(db_path), read_only=True)


def apply_min_count(count: int) -> dict[str, Any]:
    """Enforce the minimum-count rule on every patient count.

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
    rows = con.execute(
        _RESEARCH_QUESTION_SQL,
        [
            METFORMIN_INGREDIENT,
            METFORMIN_INGREDIENT,
            MIN_AGE,
            DIABETES_SNOMED,
            HBA1C_LOINC,
            HBA1C_THRESHOLD,
        ],
    ).fetchall()
    return int(rows[0][0]) if rows else 0


def get_research_question_result(out_dir: Path) -> dict[str, Any]:
    """Query the clean store and return the minimum-count-guarded answer."""
    con = _connect_readonly(out_dir)
    try:
        raw_count = count_research_question(con)
        shift_rows = dict(
            con.execute(
                "SELECT rule, rows_affected FROM run_report WHERE file = 'pipeline'"
            ).fetchall()
        )
    finally:
        con.close()

    enabled = shift_rows.get(FLAG_DATE_SHIFT_ENABLED)
    matched = shift_rows.get(FLAG_DATE_SHIFT_MATCHED)
    if enabled == 1 and matched == 1:
        date_shift_check: dict[str, Any] = {
            "status": "passed",
            "shifted": True,
            "answers_match": True,
        }
    elif enabled == 0:
        date_shift_check = {
            "status": "skipped",
            "shifted": False,
            "answers_match": None,
        }
    else:
        date_shift_check = {
            "status": "not_run",
            "shifted": False,
            "answers_match": None,
        }

    guarded = apply_min_count(raw_count)
    return {
        "question": RESEARCH_QUESTION_TEXT,
        **guarded,
        "date_shift_check": date_shift_check,
    }


def get_catalog(out_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Return diagnoses, drugs, and numeric labs with at least 10 distinct patients."""
    con = _connect_readonly(out_dir)
    try:
        diag_rows = con.execute(
            """
            SELECT code, MIN(description) AS description, COUNT(DISTINCT pid) AS cnt
            FROM conditions
            GROUP BY code
            ORDER BY cnt DESC, code
            """
        ).fetchall()
        drug_rows = con.execute(
            """
            SELECT ingredient, COUNT(DISTINCT pid) AS cnt
            FROM medication_ingredients
            GROUP BY ingredient
            ORDER BY cnt DESC, ingredient
            """
        ).fetchall()
        lab_rows = con.execute(
            """
            SELECT code, MIN(description) AS description, MIN(unit) AS unit, COUNT(DISTINCT pid) AS cnt
            FROM observations
            WHERE value_num IS NOT NULL
            GROUP BY code
            ORDER BY cnt DESC, code
            """
        ).fetchall()
    finally:
        con.close()

    diagnoses: list[dict[str, Any]] = []
    for code, description, cnt in diag_rows:
        guarded = apply_min_count(int(cnt))
        if guarded["status"] == "ok":
            diagnoses.append(
                {
                    "code": code,
                    "description": description or code,
                    "patient_count": guarded["count"],
                }
            )

    drugs: list[dict[str, Any]] = []
    for ingredient, cnt in drug_rows:
        guarded = apply_min_count(int(cnt))
        if guarded["status"] == "ok":
            drugs.append(
                {
                    "name": ingredient,
                    "patient_count": guarded["count"],
                }
            )

    labs: list[dict[str, Any]] = []
    for code, description, unit, cnt in lab_rows:
        guarded = apply_min_count(int(cnt))
        if guarded["status"] == "ok":
            labs.append(
                {
                    "code": code,
                    "description": description or code,
                    "unit": unit,
                    "patient_count": guarded["count"],
                }
            )

    return {"diagnoses": diagnoses, "drugs": drugs, "labs": labs}


def query_patient_count(
    out_dir: Path,
    diagnosis_code: str | None = None,
    drug: str | None = None,
    lab_code: str | None = None,
    lab_op: str | None = None,
    lab_value: float | None = None,
) -> dict[str, Any]:
    """Count distinct patients matching the given AND-combined filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if diagnosis_code is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM conditions c WHERE c.pid = p.pid AND c.code = ?)"
        )
        params.append(diagnosis_code)

    if drug is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM medication_ingredients mi WHERE mi.pid = p.pid AND mi.ingredient = ?)"
        )
        params.append(drug.strip().lower())

    if lab_code is not None:
        if lab_op is None or lab_op not in _LAB_OPS or lab_value is None:
            raise ValueError("Lab filter requires a valid code, operator, and numeric value.")
        sql_op = _LAB_OPS[lab_op]
        clauses.append(
            f"EXISTS (SELECT 1 FROM observations o "
            f"WHERE o.pid = p.pid AND o.code = ? AND o.value_num IS NOT NULL AND o.value_num {sql_op} ?)"
        )
        params.extend([lab_code, float(lab_value)])

    sql = "SELECT COUNT(DISTINCT p.pid) FROM patients p"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)

    con = _connect_readonly(out_dir)
    try:
        rows = con.execute(sql, params).fetchall()
    finally:
        con.close()

    raw_count = int(rows[0][0]) if rows else 0
    return apply_min_count(raw_count)


def _rule_kind(rule: str, file_name: str) -> str:
    """Classify a run_report rule as flag, normalized, removed or rejected."""
    if rule in FLAG_RULES:
        return "flag"
    if rule in NORMALIZATION_RULES.get(file_name, ()):
        return "normalized"
    return "removed" if rule == REASON_DUPLICATE_ROW else "rejected"


def get_quality_report(out_dir: Path) -> dict[str, Any]:
    """Return pipeline data-quality counts per file and rule (no row-level data).

    These count source rows, not patients, so the minimum-count rule does not apply.
    """
    con = _connect_readonly(out_dir)
    try:
        rows = con.execute(
            """
            SELECT rule, file, rows_affected
            FROM run_report
            ORDER BY file, rule
            """
        ).fetchall()
    finally:
        con.close()

    file_order = ("patients.csv", "conditions.csv", "medications.csv", "observations.csv")
    per_file: dict[str, dict[str, Any]] = {
        name: {"file": name, "read": 0, "kept": 0, "rejected": 0, "removed": 0, "rules": []}
        for name in file_order
    }
    rules: list[dict[str, Any]] = []

    for rule, file_name, affected in rows:
        if file_name == "pipeline":
            continue
        count = int(affected)
        entry = per_file.setdefault(
            file_name,
            {"file": file_name, "read": 0, "kept": 0, "rejected": 0, "removed": 0, "rules": []},
        )
        if rule == "rows_read":
            entry["read"] = count
        elif rule == "rows_kept":
            entry["kept"] = count
        else:
            kind = _rule_kind(rule, file_name)
            if kind == "removed":
                entry["removed"] += count
            elif kind == "rejected":
                entry["rejected"] += count
            detail = {
                "rule": rule,
                "file": file_name,
                "rows_affected": count,
                "kind": kind,
                "note": RULE_NOTES.get(rule, ""),
            }
            entry["rules"].append(detail)
            rules.append(detail)

    return {"files": list(per_file.values()), "rules": rules}
