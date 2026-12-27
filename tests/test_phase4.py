"""Phase 4 tests for date shifting, leap-day/birthday preservation, and bad-input scenarios."""

from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from clinveil import store
from clinveil.api import create_app
from clinveil.privacy import patient_date_offset, pseudonymize
from clinveil.queries import count_research_question
from clinveil.report import run_bad_inputs, save_bad_inputs_report

FIXED_RUN_DATE = date(2026, 12, 27)


def test_patient_date_offset_range_nonzero_and_deterministic() -> None:
    secret = b"shift-test-secret"
    offsets = [patient_date_offset(f"SYN-{i}", secret) for i in range(5000)]
    assert all(-180 <= o <= 180 and o != 0 for o in offsets)
    assert min(offsets) < -170
    assert max(offsets) > 170
    assert patient_date_offset("SYN-42", secret) == patient_date_offset(" SYN-42 ", secret)
    assert patient_date_offset("SYN-42", secret) != patient_date_offset("SYN-42", b"other-secret")


def test_date_shift_consistency_leap_day_and_no_original_dates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_str = "phase4-leap-shift-secret"
    secret = secret_str.encode("utf-8")
    monkeypatch.setenv("CLINVEIL_SECRET", secret_str)

    data_dir = tmp_path / "data"
    data_dir.mkdir()

    # Leap-day birth + exact 18th-birthday boundary (2000-02-29 -> turns 18 on 2018-03-01, 17 on 2018-02-28)
    raw_patients = [
        ("LEAP-18", date(2000, 2, 29), date(2021, 6, 15), date(2018, 3, 1), date(2018, 4, 1)),
        ("LEAP-17", date(2000, 2, 29), None, date(2018, 2, 28), date(2018, 4, 1)),
        ("REG-ADULT", date(1985, 7, 10), None, date(2019, 1, 1), date(2019, 2, 1)),
    ]

    p_lines = ["Id,BIRTHDATE,DEATHDATE,GENDER"]
    c_lines = ["START,STOP,PATIENT,CODE,DESCRIPTION"]
    m_lines = ["START,STOP,PATIENT,CODE,DESCRIPTION"]
    o_lines = ["DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE"]

    for raw_id, bdate, ddate, mstart, odate in raw_patients:
        p_lines.append(f"{raw_id},{bdate.isoformat()},{ddate.isoformat() if ddate else ''},F")
        c_lines.append(f"{mstart.isoformat()},,{raw_id},44054006,Diabetes")
        m_lines.append(f"{mstart.isoformat()}T00:00:00Z,,{raw_id},860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet")
        o_lines.append(f"{odate.isoformat()}T00:00:00Z,{raw_id},4548-4,Hemoglobin A1c,6.8,%,numeric")

    (data_dir / "patients.csv").write_text("\n".join(p_lines) + "\n", encoding="utf-8")
    (data_dir / "conditions.csv").write_text("\n".join(c_lines) + "\n", encoding="utf-8")
    (data_dir / "medications.csv").write_text("\n".join(m_lines) + "\n", encoding="utf-8")
    (data_dir / "observations.csv").write_text("\n".join(o_lines) + "\n", encoding="utf-8")

    unshifted_dir = tmp_path / "unshifted"
    shifted_dir = tmp_path / "shifted"

    store.run_pipeline(data_dir, unshifted_dir, run_date=FIXED_RUN_DATE, shift=False)
    res_shifted = store.run_pipeline(data_dir, shifted_dir, run_date=FIXED_RUN_DATE, shift=True)
    assert res_shifted.shifted is True
    assert res_shifted.date_shift_matched is True

    con_u = duckdb.connect(str(unshifted_dir / "clinveil.duckdb"), read_only=True)
    con_s = duckdb.connect(str(shifted_dir / "clinveil.duckdb"), read_only=True)
    try:
        # Shifted and unshifted research answers match (LEAP-18 and REG-ADULT qualify; LEAP-17 does not)
        assert count_research_question(con_u) == 2
        assert count_research_question(con_s) == 2

        for raw_id, bdate, ddate, mstart, odate in raw_patients:
            pid = pseudonymize(raw_id, secret)
            off = timedelta(days=patient_date_offset(raw_id, secret))

            s_bdate, s_ddate = con_s.execute(
                "SELECT birth_date, death_date FROM patients WHERE pid = ?", [pid]
            ).fetchone()
            assert s_bdate == bdate + off
            assert s_bdate != bdate  # original birth_date is not stored
            if ddate is not None:
                assert s_ddate == ddate + off
                assert s_ddate != ddate

            s_cdate = con_s.execute(
                "SELECT start_date FROM conditions WHERE pid = ?", [pid]
            ).fetchone()[0]
            assert s_cdate == mstart + off

            s_mdate, s_age = con_s.execute(
                "SELECT start_date, age_at_start FROM medications WHERE pid = ?", [pid]
            ).fetchone()
            assert s_mdate == mstart + off

            s_idate, s_iage = con_s.execute(
                "SELECT start_date, age_at_start FROM medication_ingredients WHERE pid = ?", [pid]
            ).fetchone()
            assert s_idate == mstart + off
            assert s_iage == s_age

            s_odate = con_s.execute(
                "SELECT obs_date FROM observations WHERE pid = ?", [pid]
            ).fetchone()[0]
            assert s_odate == odate + off

            # Pre-shift age_at_start is preserved identically across shifting
            u_age = con_u.execute(
                "SELECT age_at_start FROM medications WHERE pid = ?", [pid]
            ).fetchone()[0]
            assert s_age == u_age
            if raw_id == "LEAP-18":
                assert s_age == 18
            elif raw_id == "LEAP-17":
                assert s_age == 17
    finally:
        con_u.close()
        con_s.close()

    # Verify API reports passed vs skipped date_shift_check
    client_s = TestClient(create_app(shifted_dir))
    assert client_s.get("/api/research-question").json()["date_shift_check"] == {
        "status": "passed",
        "shifted": True,
        "answers_match": True,
    }
    client_u = TestClient(create_app(unshifted_dir))
    assert client_u.get("/api/research-question").json()["date_shift_check"] == {
        "status": "skipped",
        "shifted": False,
        "answers_match": None,
    }


def test_date_shift_mismatch_fails_without_writing_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CLINVEIL_SECRET", "mismatch-test-secret")
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "patients.csv").write_text("Id,BIRTHDATE,DEATHDATE,GENDER\nP1,1980-01-01,,F\n", encoding="utf-8")
    (data_dir / "conditions.csv").write_text("START,STOP,PATIENT,CODE,DESCRIPTION\n", encoding="utf-8")
    (data_dir / "medications.csv").write_text("START,STOP,PATIENT,CODE,DESCRIPTION\n", encoding="utf-8")
    (data_dir / "observations.csv").write_text("DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE\n", encoding="utf-8")

    calls = iter([10, 11])
    monkeypatch.setattr(store, "count_research_question", lambda _con: next(calls))

    out_dir = tmp_path / "out"
    with pytest.raises(ValueError, match="Date shift check failed"):
        store.run_pipeline(data_dir, out_dir, run_date=FIXED_RUN_DATE, shift=True)
    assert not (out_dir / "clinveil.duckdb").exists()


def test_bad_inputs_scenarios_and_endpoint(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))

    # Before `break` has been run, API returns a helpful not_run response.
    before = client.get("/api/bad-inputs")
    assert before.status_code == 200
    before_body = before.json()
    assert before_body["status"] == "not_run"
    assert before_body["has_report"] is False
    assert before_body["scenarios"] == []
    assert "clinveil break" in before_body["message"]

    report = run_bad_inputs()
    assert report["all_passed"] is True
    assert len(report["scenarios"]) == 5
    for item in report["scenarios"]:
        assert item["passed"] is True

    save_bad_inputs_report(report, tmp_path)
    resp = client.get("/api/bad-inputs")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["has_report"] is True
    assert body["all_passed"] is True
    assert "BAD-TEST-" not in resp.text
