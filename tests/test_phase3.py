"""Phase 3 tests for the ClinVeil FastAPI query API and safety rules."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clinveil.api import create_app
from clinveil.queries import REFUSAL_REASON, query_patient_count
from clinveil.store import run_pipeline

FIXED_RUN_DATE = date(2026, 12, 27)


def _build_api_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create a made-up cohort with exact 9-patient and 10-patient groups."""
    monkeypatch.setenv("CLINVEIL_SECRET", "phase3-api-test-secret")
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    patients = ["Id,BIRTHDATE,DEATHDATE,GENDER"]
    conditions = ["START,STOP,PATIENT,CODE,DESCRIPTION"]
    medications = ["START,STOP,PATIENT,CODE,DESCRIPTION"]
    observations = ["DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE"]

    # 10 qualifying patients for T2D (44054006) + metformin + HbA1c > 5.7
    # 9 of them also have a rare group (RARE-9, drug 'aspirin', lab '9000-9').
    for i in range(1, 11):
        pid = f"SYNTH-{i:03d}"
        patients.append(f"{pid},1980-01-01,,{'F' if i % 2 == 0 else 'M'}")
        conditions.append(f"2019-01-01,,{pid},44054006,Diabetes")
        medications.append(f"2019-02-01T00:00:00Z,,{pid},860975,24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet")
        observations.append(f"2019-03-01T00:00:00Z,{pid},4548-4,Hemoglobin A1c,6.5,%,numeric")
        if i <= 9:
            conditions.append(f"2019-04-01,,{pid},RARE9,Rare condition nine")
            medications.append(f"2019-04-01T00:00:00Z,,{pid},243670,Aspirin 81 MG Oral Tablet")
            observations.append(f"2019-04-01T00:00:00Z,{pid},9000-9,Rare lab nine,1.0,mg/dL,numeric")

    # 1 extra patient with only HbA1c == 5.7 (not > 5.7) and a unique 1-patient condition
    patients.append("SYNTH-011,1990-01-01,,F")
    conditions.append("2020-01-01,,SYNTH-011,SOLO1,Solo condition")
    observations.append("2020-02-01T00:00:00Z,SYNTH-011,4548-4,Hemoglobin A1c,5.7,%,numeric")

    # Duplicate row to verify quality report reflects removed counts
    observations.append(observations[-1])

    (data_dir / "patients.csv").write_text("\n".join(patients) + "\n", encoding="utf-8")
    (data_dir / "conditions.csv").write_text("\n".join(conditions) + "\n", encoding="utf-8")
    (data_dir / "medications.csv").write_text("\n".join(medications) + "\n", encoding="utf-8")
    (data_dir / "observations.csv").write_text("\n".join(observations) + "\n", encoding="utf-8")

    out_dir = tmp_path / "build"
    run_pipeline(data_dir=data_dir, out_dir=out_dir, run_date=FIXED_RUN_DATE)
    return out_dir


def test_catalog_hides_items_under_10_patients(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out_dir = _build_api_fixture(tmp_path, monkeypatch)
    client = TestClient(create_app(out_dir))

    resp = client.get("/api/catalog")
    assert resp.status_code == 200
    body = resp.json()

    diag_codes = {d["code"] for d in body["diagnoses"]}
    drug_names = {d["name"] for d in body["drugs"]}
    lab_codes = {l["code"] for l in body["labs"]}

    assert "44054006" in diag_codes
    assert "RARE9" not in diag_codes
    assert "SOLO1" not in diag_codes

    assert "metformin" in drug_names
    assert "aspirin" not in drug_names

    assert "4548-4" in lab_codes
    assert "9000-9" not in lab_codes

    # Verify no patient pseudonyms leak into catalog
    assert "P_" not in resp.text


def test_query_count_boundaries_and_identical_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = _build_api_fixture(tmp_path, monkeypatch)
    client = TestClient(create_app(out_dir))

    expected_refusal = {"status": "refused", "reason": REFUSAL_REASON}

    # Count == 10 is allowed
    r_ten = client.post(
        "/api/query/count",
        json={
            "diagnosis_code": "44054006",
            "drug": "Metformin",
            "lab": {"code": "4548-4", "op": ">", "value": 5.7},
        },
    )
    assert r_ten.status_code == 200
    assert r_ten.json() == {"status": "ok", "count": 10}

    # Count == 9, count == 1, count == 0, and unknown codes ALL return identical refusals
    refusal_payloads = [
        {"diagnosis_code": "RARE9"},
        {"drug": "aspirin"},
        {"lab": {"code": "9000-9", "op": "=", "value": 1.0}},
        {"diagnosis_code": "SOLO1"},
        {"diagnosis_code": "UNKNOWN999"},
        {"drug": "nonexistent"},
        {"lab": {"code": "0000-0", "op": ">", "value": 1.0}},
    ]
    for payload in refusal_payloads:
        resp = client.post("/api/query/count", json=payload)
        assert resp.status_code == 200
        assert resp.json() == expected_refusal
        assert "count" not in resp.json()


def test_strict_validation_and_injection_safety(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = _build_api_fixture(tmp_path, monkeypatch)
    client = TestClient(create_app(out_dir))

    bad_payloads = [
        {"diagnosis_code": "44054006' OR '1'='1"},
        {"diagnosis_code": "44054006; DROP TABLE patients; --"},
        {"drug": "metformin' OR 1=1 --"},
        {"lab": {"code": "4548-4", "op": "LIKE", "value": 5.7}},
        {"lab": {"code": "4548-4", "op": ">", "value": "NaN"}},
        {"lab": {"code": "4548-4", "op": ">", "value": "Infinity"}},
        {"unknown_field": "nope"},
        {"diagnosis_code": ""},
    ]
    for payload in bad_payloads:
        resp = client.post("/api/query/count", json=payload)
        assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}"

    # Direct query-layer call with SQL injection string is also parameterized & safe
    assert query_patient_count(out_dir, diagnosis_code="' OR 1=1 --") == {
        "status": "refused",
        "reason": REFUSAL_REASON,
    }


def test_research_question_and_quality_endpoints_no_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = _build_api_fixture(tmp_path, monkeypatch)
    client = TestClient(create_app(out_dir))

    rq = client.get("/api/research-question")
    assert rq.status_code == 200
    rq_body = rq.json()
    assert rq_body["status"] == "ok"
    assert rq_body["count"] == 10
    assert rq_body["date_shift_check"]["status"] == "not_run"
    assert "P_" not in rq.text

    qual = client.get("/api/quality")
    assert qual.status_code == 200
    qual_body = qual.json()
    obs_entry = next(f for f in qual_body["files"] if f["file"] == "observations.csv")
    assert obs_entry["removed"] == 1
    assert "P_" not in qual.text
    assert "SYNTH-" not in qual.text


def test_missing_store_returns_503(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path / "does-not-exist"))
    for method, url, body in [
        ("GET", "/api/catalog", None),
        ("POST", "/api/query/count", {}),
        ("GET", "/api/research-question", None),
        ("GET", "/api/quality", None),
    ]:
        resp = client.request(method, url, json=body)
        assert resp.status_code == 503
        assert "does-not-exist" not in resp.text
