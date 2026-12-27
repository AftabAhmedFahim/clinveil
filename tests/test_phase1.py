"""Phase 1 tests for ingestion, validation, rejection log, privacy, and normalization."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from clinveil.config import (
    FLAG_AFTER_DEATH,
    FLAG_INVALID_DEATH_DATE,
    FLAG_INVALID_STOP,
    FLAG_STOP_BEFORE_START,
    FLAG_UNMAPPED_DRUG,
    REASON_DATE_OUT_OF_RANGE,
    REASON_DUPLICATE_ROW,
    REASON_IMPLAUSIBLE_VALUE,
    REASON_INVALID_DATE,
    REASON_MALFORMED_ROW,
    REASON_MISSING_REQUIRED,
    REASON_UNKNOWN_PATIENT,
    REASON_UNKNOWN_UNIT,
)
from clinveil.normalize import (
    completed_years,
    normalize_medication,
    normalize_observation_value,
    parse_date,
)
from clinveil.privacy import pseudonymize
from clinveil.store import run_pipeline

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXED_RUN_DATE = date(2026, 12, 27)


def test_pseudonymize_stable_and_no_blank_hash() -> None:
    secret_a = b"secret-a"
    secret_b = b"secret-b"
    p1 = pseudonymize("TEST-P-001", secret_a)
    assert p1.startswith("P_")
    assert p1 == pseudonymize(" TEST-P-001 ", secret_a)
    assert p1 != pseudonymize("TEST-P-001", secret_b)
    assert "TEST-P-001" not in p1
    assert pseudonymize("   ", secret_a) == ""


def test_parse_date_preserves_calendar_date_without_tz_conversion() -> None:
    assert parse_date("2020-05-01") == date(2020, 5, 1)
    assert parse_date("2018-05-09T23:59:00-08:00") == date(2018, 5, 9)
    assert parse_date("2018-05-10T00:05:00+09:00") == date(2018, 5, 10)
    assert parse_date("2026-02-30") is None
    assert parse_date("not-a-date") is None
    assert parse_date("2020-05-01T25:00:00Z") is None


def test_completed_years_boundary() -> None:
    birth = date(2000, 5, 10)
    assert completed_years(birth, date(2018, 5, 9)) == 17
    assert completed_years(birth, date(2018, 5, 10)) == 18
    assert completed_years(date(2000, 2, 29), date(2018, 2, 28)) == 17
    assert completed_years(date(2000, 2, 29), date(2018, 3, 1)) == 18


def test_normalize_medication_generic_combo_brand_and_unmapped() -> None:
    name, ings, ok = normalize_medication(
        "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"
    )
    assert ok is True
    assert name == "metformin"
    assert ings == ("metformin",)

    name, ings, ok = normalize_medication(
        "Sitagliptin 50 MG / Metformin hydrochloride 500 MG Oral Tablet"
    )
    assert ok is True
    assert "metformin" in ings
    assert "sitagliptin" in ings
    assert name == "sitagliptin / metformin"

    name, ings, ok = normalize_medication("Jolivette 28 Day Pack")
    assert ok is True
    assert ings == ("norethindrone",)

    name, ings, ok = normalize_medication("12345")
    assert ok is False
    assert ings == ()

    # Any description containing metformin (even inside parens or unseen brands) emits metformin.
    for tricky in (
        "Glucophage (Metformin HCl 500mg)",
        "Jolivette + Metformin",
        "99999 metformin",
    ):
        _, tricky_ings, tricky_ok = normalize_medication(tricky)
        assert tricky_ok is True
        assert "metformin" in tricky_ings


def test_normalize_observation_conversions_and_rejects() -> None:
    # HbA1c mmol/mol -> %
    val, text, unit, err, _ = normalize_observation_value("4548-4", "50", "mmol/mol", "numeric")
    assert err is None and text is None and unit == "%"
    assert val == pytest.approx(0.09148 * 50 + 2.152)

    # HbA1c unknown unit & implausible bounds
    assert normalize_observation_value("4548-4", "6.0", "mg/dL", "numeric")[3] == REASON_UNKNOWN_UNIT
    assert normalize_observation_value("4548-4", "1.9", "%", "numeric")[3] == REASON_IMPLAUSIBLE_VALUE
    assert normalize_observation_value("4548-4", "25.1", "%", "numeric")[3] == REASON_IMPLAUSIBLE_VALUE
    assert normalize_observation_value("4548-4", "", "%", "numeric")[3] == REASON_MISSING_REQUIRED
    assert normalize_observation_value("4548-4", "bad", "%", "numeric")[3] == REASON_IMPLAUSIBLE_VALUE

    # Globulin g/L -> g/dL, ALT [iU]/L -> U/L, eGFR mL/min -> mL/min/{1.73_m2}
    assert normalize_observation_value("10834-0", "30", "g/L", "numeric")[:4] == (3.0, None, "g/dL", None)
    assert normalize_observation_value("1742-6", "25", "[iU]/L", "numeric")[:4] == (25.0, None, "U/L", None)
    assert normalize_observation_value("33914-3", "88", "mL/min", "numeric")[:4] == (
        88.0,
        None,
        "mL/min/{1.73_m2}",
        None,
    )

    # Text observations keep text and drop unit
    assert normalize_observation_value("69453-9", "Some cause", "null", "text")[:4] == (
        None,
        "Some cause",
        None,
        None,
    )


def test_missing_required_column_fails_cleanly(tmp_path: Path) -> None:
    (tmp_path / "patients.csv").write_text("Id,BIRTHDATE\nP1,2000-01-01\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"patients\.csv: missing required column"):
        run_pipeline(data_dir=tmp_path, out_dir=tmp_path / "out", run_date=FIXED_RUN_DATE)


def test_pipeline_end_to_end_on_fixtures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLINVEIL_SECRET", "unit-test-secret-key")
    out_dir = tmp_path / "build"
    result = run_pipeline(data_dir=FIXTURES_DIR, out_dir=out_dir, run_date=FIXED_RUN_DATE)

    stats_by_file = {s.file: s for s in result.stats}

    # Check accounting totals on every file.
    for s in result.stats:
        assert s.rows_read == s.rows_kept + s.rows_rejected + s.rows_removed

    # Patients: 8 read -> 3 kept (1 invalid_death_date cleared), 1 dup removed, 4 rejected
    ps = stats_by_file["patients.csv"]
    assert (ps.rows_read, ps.rows_kept, ps.rows_removed, ps.rows_rejected) == (8, 3, 1, 4)
    assert ps.reasons[REASON_DUPLICATE_ROW] == 1
    assert ps.reasons[REASON_INVALID_DATE] == 1
    assert ps.reasons[REASON_MISSING_REQUIRED] == 1
    assert ps.reasons[REASON_DATE_OUT_OF_RANGE] == 1
    assert ps.reasons[REASON_MALFORMED_ROW] == 1
    assert ps.flags[FLAG_INVALID_DEATH_DATE] == 1

    # Conditions: 9 read -> 3 kept (1 stop_before_start cleared, 1 after_death), 1 dup removed, 5 rejected
    cs = stats_by_file["conditions.csv"]
    assert (cs.rows_read, cs.rows_kept, cs.rows_removed, cs.rows_rejected) == (9, 3, 1, 5)
    assert cs.reasons[REASON_DUPLICATE_ROW] == 1
    assert cs.reasons[REASON_UNKNOWN_PATIENT] == 1
    assert cs.reasons[REASON_MISSING_REQUIRED] == 1
    assert cs.reasons[REASON_INVALID_DATE] == 1
    assert cs.reasons[REASON_DATE_OUT_OF_RANGE] == 1
    assert cs.reasons[REASON_MALFORMED_ROW] == 1
    assert cs.flags[FLAG_STOP_BEFORE_START] == 1
    assert cs.flags[FLAG_AFTER_DEATH] == 1

    # Medications: 6 read -> 5 kept (1 stop_before_start cleared, 1 after_death, 1 unmapped), 1 rejected
    ms = stats_by_file["medications.csv"]
    assert (ms.rows_read, ms.rows_kept, ms.rows_removed, ms.rows_rejected) == (6, 5, 0, 1)
    assert ms.reasons[REASON_UNKNOWN_PATIENT] == 1
    assert ms.flags[FLAG_STOP_BEFORE_START] == 1
    assert ms.flags[FLAG_AFTER_DEATH] == 1
    assert result.unmapped_descriptions["12345"] == 1

    # Observations: 16 read -> 8 kept (incl. 1 after_death), 1 dup removed, 7 rejected
    os_ = stats_by_file["observations.csv"]
    assert (os_.rows_read, os_.rows_kept, os_.rows_removed, os_.rows_rejected) == (16, 8, 1, 7)
    assert os_.reasons[REASON_DUPLICATE_ROW] == 1
    assert os_.reasons[REASON_UNKNOWN_UNIT] == 1
    assert os_.reasons[REASON_IMPLAUSIBLE_VALUE] == 2
    assert os_.reasons[REASON_MISSING_REQUIRED] == 1
    assert os_.reasons[REASON_UNKNOWN_PATIENT] == 1
    assert os_.reasons[REASON_INVALID_DATE] == 1
    assert os_.reasons[REASON_DATE_OUT_OF_RANGE] == 1
    assert os_.flags[FLAG_AFTER_DEATH] == 1

    # Inspect DuckDB store directly
    con = duckdb.connect(str(result.db_path), read_only=True)
    try:
        # Check exact clean table schema expectations
        p_cols = [r[0] for r in con.execute("DESCRIBE patients").fetchall()]
        assert p_cols == ["pid", "birth_date", "death_date", "sex"]

        # Check age_at_start boundary (2018-05-09 -> 17, 2018-05-10 -> 18)
        ages = sorted(
            r[0] for r in con.execute("SELECT age_at_start FROM medications WHERE generic_name LIKE '%metformin%'").fetchall()
        )
        assert ages == [17, 18]

        # Check combination drug keeps metformin in medication_ingredients
        met_rows = con.execute(
            "SELECT COUNT(*) FROM medication_ingredients WHERE ingredient = 'metformin'"
        ).fetchone()[0]
        assert met_rows == 2

        # Check converted HbA1c value stored in %
        hba1c_vals = [
            r[0]
            for r in con.execute(
                "SELECT value_num FROM observations WHERE code = '4548-4' ORDER BY obs_date"
            ).fetchall()
        ]
        assert hba1c_vals[0] == pytest.approx(6.5)
        assert hba1c_vals[1] == pytest.approx(0.09148 * 50 + 2.152)

        # Check stop_before_start rows were kept with stop_date cleared to NULL
        cond_stop = con.execute(
            "SELECT stop_date FROM conditions WHERE code = '15777000'"
        ).fetchone()
        assert cond_stop == (None,)
        med_stop = con.execute(
            "SELECT stop_date FROM medications WHERE code = '314076'"
        ).fetchone()
        assert med_stop == (None,)
        sbs_report = con.execute(
            "SELECT file, rows_affected FROM run_report WHERE rule = ? ORDER BY file",
            [FLAG_STOP_BEFORE_START],
        ).fetchall()
        assert sbs_report == [("conditions.csv", 1), ("medications.csv", 1)]

        # Check unmapped drug count recorded in run_report AND fallback row exists in medication_ingredients
        unmapped = con.execute(
            "SELECT rows_affected FROM run_report WHERE rule = ?", [FLAG_UNMAPPED_DRUG]
        ).fetchone()
        assert unmapped == (1,)
        fallback_ing = con.execute(
            "SELECT COUNT(*) FROM medication_ingredients WHERE ingredient = '12345'"
        ).fetchone()[0]
        assert fallback_ing == 1

        # Check patient with death_date < birth_date was kept with death_date cleared
        bad_death_cleared = con.execute(
            "SELECT COUNT(*) FROM patients WHERE death_date IS NULL"
        ).fetchone()[0]
        assert bad_death_cleared == 2

        # Ensure NO raw patient values or IDs leaked into ANY table
        raw_forbidden = [
            "TEST-P-001", "TEST-P-002", "UNKNOWN-999", "UNKNOWN-888", "UNKNOWN-777",
            "AliceFake", "BobFake", "ExampleOne", "ExampleTwo",
            "000-00-0001", "101 Fake St", "ENC-1", "ENC-20",
        ]
        tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
        for table in tables:
            rows = con.execute(f"SELECT * FROM {table}").fetchall()
            blob = "\n".join(str(v) for row in rows for v in row if v is not None)
            for forbidden in raw_forbidden:
                assert forbidden not in blob, f"Leaked {forbidden!r} in table {table}"
    finally:
        con.close()


def test_bad_stop_and_bad_deathdate_are_cleared_and_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bad STOP or DEATHDATE (unreadable, future, before birth) keeps row with NULL and flags."""
    monkeypatch.setenv("CLINVEIL_SECRET", "bad-stop-death-secret")
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "patients.csv").write_text(
        "\n".join([
            "Id,BIRTHDATE,DEATHDATE,GENDER",
            "BD-1,1990-01-01,2026-02-30,F",  # unreadable death
            "BD-2,1990-01-01,2099-01-01,M",  # future death
            "BD-3,1990-01-01,1980-01-01,F",  # death before birth
        ]) + "\n",
        encoding="utf-8",
    )
    (data_dir / "conditions.csv").write_text(
        "\n".join([
            "START,STOP,PATIENT,CODE,DESCRIPTION",
            "2020-01-01,2026-02-30,BD-1,44054006,Diabetes",  # unreadable stop
            "2020-01-01,2099-01-01,BD-2,44054006,Diabetes",  # future stop
            "2020-01-01,1985-01-01,BD-3,44054006,Diabetes",  # stop before birth
        ]) + "\n",
        encoding="utf-8",
    )
    (data_dir / "medications.csv").write_text(
        "\n".join([
            "START,STOP,PATIENT,CODE,DESCRIPTION",
            "2020-01-01T00:00:00Z,bad-date,BD-1,860975,Metformin 500 MG Tablet",
            "2020-01-01T00:00:00Z,2099-01-01T00:00:00Z,BD-2,860975,Metformin 500 MG Tablet",
            "2020-01-01T00:00:00Z,1985-01-01T00:00:00Z,BD-3,860975,Metformin 500 MG Tablet",
        ]) + "\n",
        encoding="utf-8",
    )
    (data_dir / "observations.csv").write_text(
        "DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE\n",
        encoding="utf-8",
    )

    result = run_pipeline(data_dir=data_dir, out_dir=tmp_path / "out", run_date=FIXED_RUN_DATE)
    stats = {s.file: s for s in result.stats}

    assert stats["patients.csv"].rows_kept == 3
    assert stats["patients.csv"].rows_rejected == 0
    assert stats["patients.csv"].flags[FLAG_INVALID_DEATH_DATE] == 3

    assert stats["conditions.csv"].rows_kept == 3
    assert stats["conditions.csv"].rows_rejected == 0
    assert stats["conditions.csv"].flags[FLAG_INVALID_STOP] == 3

    assert stats["medications.csv"].rows_kept == 3
    assert stats["medications.csv"].rows_rejected == 0
    assert stats["medications.csv"].flags[FLAG_INVALID_STOP] == 3

    con = duckdb.connect(str(result.db_path), read_only=True)
    try:
        assert con.execute("SELECT COUNT(*) FROM patients WHERE death_date IS NOT NULL").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM conditions WHERE stop_date IS NOT NULL").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM medications WHERE stop_date IS NOT NULL").fetchone()[0] == 0
    finally:
        con.close()
