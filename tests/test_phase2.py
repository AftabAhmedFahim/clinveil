"""Phase 2 tests for the research question logic and minimum-count guard."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from clinveil.queries import (
    REFUSAL_REASON,
    apply_min_count,
    count_research_question,
    get_research_question_result,
)
from clinveil.store import run_pipeline

FIXED_RUN_DATE = date(2026, 12, 27)


def test_apply_min_count_refuses_below_10_with_same_message() -> None:
    expected = {"status": "refused", "reason": REFUSAL_REASON}
    for n in range(0, 10):
        assert apply_min_count(n) == expected
    assert apply_min_count(10) == {"status": "ok", "count": 10}
    assert apply_min_count(42) == {"status": "ok", "count": 42}


def test_research_question_boundaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify age, combo drug, diagnosis, HbA1c threshold, date, and distinct rules."""
    monkeypatch.setenv("CLINVEIL_SECRET", "phase2-test-secret")
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    patients_lines = [
        "Id,BIRTHDATE,DEATHDATE,GENDER",
        "P-QUAL-1,2000-05-10,,F",  # turns 18 on 2018-05-10 -> QUALIFIES (combo metformin, diag before)
        "P-QUAL-2,1980-01-01,,M",  # multiple high HbA1c rows -> counted ONCE
        "P-AGE-17,2000-05-10,,F",  # first metformin 2018-05-09 (age 17) even though later row at 18 -> EXCLUDED
        "P-EXACT-57,1990-01-01,,M",  # HbA1c == 5.7 -> EXCLUDED
        "P-SAME-DAY,1990-01-01,,M",  # HbA1c > 5.7 on same day as first metformin -> EXCLUDED
        "P-NO-T2D,1990-01-01,,M",  # only prediabetes 15777000 -> EXCLUDED
        "P-EARLY-OBS,1990-01-01,,F",  # HbA1c > 5.7 before first metformin -> EXCLUDED
    ]
    conditions_lines = [
        "START,STOP,PATIENT,CODE,DESCRIPTION",
        "2010-01-01,,P-QUAL-1,44054006,Diabetes",  # earlier than metformin -> still counts
        "2021-01-01,,P-QUAL-2,44054006,Diabetes",  # later than metformin -> still counts
        "2018-01-01,,P-AGE-17,44054006,Diabetes",
        "2018-01-01,,P-EXACT-57,44054006,Diabetes",
        "2018-01-01,,P-SAME-DAY,44054006,Diabetes",
        "2018-01-01,,P-NO-T2D,15777000,Prediabetes",
        "2018-01-01,,P-EARLY-OBS,44054006,Diabetes",
    ]
    medications_lines = [
        "START,STOP,PATIENT,CODE,DESCRIPTION",
        # Combination metformin on exact 18th birthday
        "2018-05-10T08:00:00Z,,P-QUAL-1,999001,Sitagliptin 50 MG / Metformin hydrochloride 500 MG Oral Tablet",
        "2019-01-01T08:00:00Z,,P-QUAL-2,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        # First metformin day before 18th birthday, second on 18th birthday
        "2018-05-09T23:59:00-08:00,,P-AGE-17,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        "2018-05-10T00:01:00+09:00,,P-AGE-17,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        "2019-01-01T00:00:00Z,,P-EXACT-57,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        "2019-01-01T00:00:00Z,,P-SAME-DAY,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        "2019-01-01T00:00:00Z,,P-NO-T2D,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
        "2019-01-01T00:00:00Z,,P-EARLY-OBS,860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet",
    ]
    observations_lines = [
        "DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
        "2018-05-11T00:00:00Z,P-QUAL-1,4548-4,Hemoglobin A1c,5.8,%,numeric",
        "2019-02-01T00:00:00Z,P-QUAL-2,4548-4,Hemoglobin A1c,6.5,%,numeric",
        "2019-03-01T00:00:00Z,P-QUAL-2,4548-4,Hemoglobin A1c,7.2,%,numeric",
        "2019-06-01T00:00:00Z,P-AGE-17,4548-4,Hemoglobin A1c,8.0,%,numeric",
        "2019-06-01T00:00:00Z,P-EXACT-57,4548-4,Hemoglobin A1c,5.7,%,numeric",
        "2019-01-01T23:59:59Z,P-SAME-DAY,4548-4,Hemoglobin A1c,8.0,%,numeric",
        "2019-06-01T00:00:00Z,P-NO-T2D,4548-4,Hemoglobin A1c,8.0,%,numeric",
        "2018-12-31T00:00:00Z,P-EARLY-OBS,4548-4,Hemoglobin A1c,8.0,%,numeric",
    ]

    (data_dir / "patients.csv").write_text("\n".join(patients_lines) + "\n", encoding="utf-8")
    (data_dir / "conditions.csv").write_text("\n".join(conditions_lines) + "\n", encoding="utf-8")
    (data_dir / "medications.csv").write_text("\n".join(medications_lines) + "\n", encoding="utf-8")
    (data_dir / "observations.csv").write_text("\n".join(observations_lines) + "\n", encoding="utf-8")

    out_dir = tmp_path / "build"
    result = run_pipeline(data_dir=data_dir, out_dir=out_dir, run_date=FIXED_RUN_DATE)

    con = duckdb.connect(str(result.db_path), read_only=True)
    try:
        assert count_research_question(con) == 2
    finally:
        con.close()

    # Minimum-count guard suppresses count 2 without leaking the number.
    guarded = get_research_question_result(out_dir)
    assert guarded["status"] == "refused"
    assert guarded["reason"] == REFUSAL_REASON
    assert "count" not in guarded
    assert guarded["date_shift_check"]["status"] == "not_run"
