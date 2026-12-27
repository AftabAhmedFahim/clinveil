"""Tests for the problems found in the pre-submission review."""

import csv
import re
from datetime import date
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from clinveil import config, store
from clinveil.api import create_app
from clinveil.cli import main
from clinveil.config import FLAG_RULES, NORMALIZATION_RULES, RULE_NOTES
from clinveil.ingest import iter_csv_rows
from clinveil.normalize import (
    fallback_drug_name,
    normalize_medication,
    normalize_observation_value,
)
from clinveil.reference import EQUIVALENT_UNITS, EXPECTED_UNITS, UNIT_CONVERSIONS

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXED_RUN_DATE = date(2026, 12, 27)

HEADERS = {
    "patients.csv": "Id,BIRTHDATE,DEATHDATE,GENDER",
    "conditions.csv": "START,STOP,PATIENT,CODE,DESCRIPTION",
    "medications.csv": "START,STOP,PATIENT,CODE,DESCRIPTION",
    "observations.csv": "DATE,PATIENT,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
}


def _write_data(folder: Path, encoding: str = "utf-8", **files: list[str]) -> Path:
    """Write the four CSVs. Keyword names are file stems; missing files get a header only."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, header in HEADERS.items():
        lines = [header, *files.get(name.removesuffix(".csv"), [])]
        (folder / name).write_text("\n".join(lines) + "\n", encoding=encoding)
    return folder


def _run(data_dir: Path, out_dir: Path) -> store.PipelineResult:
    return store.run_pipeline(data_dir, out_dir, run_date=FIXED_RUN_DATE)


def _rows(out_dir: Path, sql: str) -> list[tuple]:
    con = duckdb.connect(str(out_dir / "clinveil.duckdb"), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


# --- 1. Globulin labels -----------------------------------------------------


@pytest.mark.parametrize(
    ("value", "unit", "stored", "rules"),
    [
        ("2.7", "g/L", 2.7, ("unit_relabelled",)),
        ("9.99", "g/L", 9.99, ("unit_relabelled",)),
        ("10", "g/L", 1.0, ("unit_converted",)),
        ("30", "g/L", 3.0, ("unit_converted",)),
        ("3.3", "g/dL", 3.3, ()),
    ],
)
def test_globulin_g_per_l_below_10_is_relabelled(
    value: str, unit: str, stored: float, rules: tuple[str, ...]
) -> None:
    result = normalize_observation_value("10834-0", value, unit, "numeric")
    assert result.value_num == pytest.approx(stored)
    assert result.unit == "g/dL"
    assert result.rules == rules


# --- 2. Rows affected per rule ----------------------------------------------


@pytest.mark.parametrize(
    ("value", "stored", "rules"),
    [
        ("70.1", 7.01, ("unit_rescaled",)),
        ("20", 2.0, ("unit_rescaled",)),
        ("19.9", 19.9, ()),
        ("7.3", 7.3, ()),
    ],
)
def test_total_protein_g_per_dl_from_20_is_divided_by_10(
    value: str, stored: float, rules: tuple[str, ...]
) -> None:
    result = normalize_observation_value("2885-2", value, "g/dL", "numeric")
    assert result.value_num == pytest.approx(stored)
    assert result.unit == "g/dL"
    assert result.rules == rules


@pytest.mark.parametrize(("value", "stored"), [("70.1", 7.01), ("15", 1.5)])
def test_total_protein_labelled_g_per_l_is_converted(value: str, stored: float) -> None:
    result = normalize_observation_value("2885-2", value, "g/L", "numeric")
    assert result.value_num == pytest.approx(stored)
    assert (result.unit, result.rules) == ("g/dL", ("unit_converted",))


def test_renamed_units_keep_the_number_and_converted_units_change_it() -> None:
    for code, labels in EQUIVALENT_UNITS.items():
        for label in labels:
            result = normalize_observation_value(code, "61.3", label, "numeric")
            assert (result.value_num, result.unit) == (61.3, EXPECTED_UNITS[code])
            assert result.rules == ("unit_renamed",)
    for code, units in UNIT_CONVERSIONS.items():
        for unit in units:
            result = normalize_observation_value(code, "61.3", unit, "numeric")
            assert result.value_num != 61.3
            assert result.rules == ("unit_converted",)


def test_every_rule_has_a_note() -> None:
    reported = {rule for rules in NORMALIZATION_RULES.values() for rule in rules} | FLAG_RULES
    reasons = {v for k, v in vars(config).items() if k.startswith("REASON_")}
    assert reported | reasons == set(RULE_NOTES)


def test_every_normalization_rule_is_counted_and_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _write_data(
        tmp_path / "data",
        patients=["P1,1980-01-01,,F", "P2,1980-01-01,2020-01-01,M"],
        medications=[
            "2019-01-01T00:00:00Z,,P1,1,Aspirin 81 MG Oral Tablet",
            "2019-01-01,2019-02-01,P1,1,aspirin",
        ],
        observations=[
            "2019-01-01T00:00:00Z,P1,10834-0,Globulin,2.7,g/L,numeric",
            "2019-01-02,P1,10834-0,Globulin,30,g/L,numeric",
            "2019-01-03,P1,1742-6,ALT,25,[iU]/L,numeric",
            "2019-01-03,P1,2885-2,Protein,70.1,g/dL,numeric",
            "2019-01-04,P1,72166-2,Smoking,Never smoker,,text",
            "2019-01-05,P1,5778-6,Color,Yellow,{nominal},text",
            "2019-01-05,P1,5778-6,Color,Yellow,{nominal},text",  # duplicate, not counted
            "2019-01-06,P1,29303009,ECG,made-up recording,,text",
        ],
    )
    out = tmp_path / "out"
    assert main(["run", "--data", str(data), "--out", str(out)]) == 0
    printed = capsys.readouterr().out

    expected = {
        ("patients.csv", "date_format"): 0,
        ("patients.csv", "blank_to_null"): 1,
        ("conditions.csv", "date_format"): 0,
        ("conditions.csv", "blank_to_null"): 0,
        ("medications.csv", "date_format"): 1,
        ("medications.csv", "blank_to_null"): 1,
        ("medications.csv", "drug_name"): 1,
        ("observations.csv", "date_format"): 1,
        ("observations.csv", "blank_to_null"): 2,
        ("observations.csv", "unit_converted"): 1,
        ("observations.csv", "unit_renamed"): 1,
        ("observations.csv", "unit_rescaled"): 1,
        ("observations.csv", "unit_relabelled"): 1,
        ("observations.csv", "text_unit_dropped"): 1,
        ("observations.csv", "waveform_dropped"): 1,
    }
    assert set(expected) == {(f, r) for f, rules in NORMALIZATION_RULES.items() for r in rules}

    in_store = {(f, r): n for r, f, n in _rows(out, "SELECT rule, file, rows_affected FROM run_report")}
    quality = TestClient(create_app(out)).get("/api/quality").json()
    in_api = {(r["file"], r["rule"]): r for r in quality["rules"]}
    for (file, rule), count in expected.items():
        assert in_store[(file, rule)] == count
        assert in_api[(file, rule)]["rows_affected"] == count
        assert in_api[(file, rule)]["note"]
        kind = "flag" if rule in ("unit_relabelled", "unit_rescaled") else "normalized"
        assert in_api[(file, rule)]["kind"] == kind
        assert re.search(rf"{re.escape(file)}\s+{rule}\s+{count}\b", printed)
    # Changed rows are kept, so they must not count as rejected or removed.
    observations = next(f for f in quality["files"] if f["file"] == "observations.csv")
    assert (observations["kept"], observations["rejected"], observations["removed"]) == (7, 0, 1)
    # The ECG row stays without its recording. Other text results are untouched.
    texts = _rows(out, "SELECT code, value_text FROM observations WHERE value_num IS NULL ORDER BY code")
    assert texts == [("29303009", None), ("5778-6", "Yellow"), ("72166-2", "Never smoker")]


# --- 3. Bad request values --------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        b'{"lab": {"code": "4548-4", "op": ">", "value": NaN}}',
        b'{"lab": {"code": "4548-4", "op": ">", "value": Infinity}}',
        b'{"lab": {"code": "4548-4", "op": ">", "value": 1e999}}',
        b'{"drug": "\\ud800"}',
        b'{"diagnosis_code": "\\ud800"}',
        b'{"\\ud800": 1}',
        b'{"drug": "\xff\xfe"}',
        b"{not json",
    ],
)
def test_unusable_json_values_return_4xx(tmp_path: Path, body: bytes) -> None:
    client = TestClient(create_app(tmp_path), raise_server_exceptions=False)
    resp = client.post(
        "/api/query/count", content=body, headers={"Content-Type": "application/json"}
    )
    assert 400 <= resp.status_code < 500
    assert "detail" in resp.json()


def test_validation_errors_do_not_echo_the_input(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    resp = client.post("/api/query/count", json={"diagnosis_code": "Jane Doe; 12 Fake St"})
    assert resp.status_code == 422
    assert "Fake" not in resp.text


@pytest.mark.parametrize("url", ["/%00", "/a%00b", "/assets/%00", "/api/%00", "/" + "a" * 5000])
def test_unusable_paths_never_return_500(tmp_path: Path, url: str) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html></html>", encoding="utf-8")
    client = TestClient(create_app(tmp_path, frontend_dist=dist), raise_server_exceptions=False)
    status = client.get(url).status_code
    assert status < 500
    if "%00" in url:
        assert 400 <= status < 500


# --- 4. Expected units ------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "unit"),
    [("2339-0", "mmol/L"), ("718-7", "banana"), ("718-7", ""), ("4548-4", ""), ("1742-6", "g/dL")],
)
def test_known_lab_with_unexpected_unit_is_rejected(code: str, unit: str) -> None:
    assert normalize_observation_value(code, "6.0", unit, "numeric").reject_reason == "unknown_unit"


def test_known_labs_accept_their_expected_unit() -> None:
    assert set(UNIT_CONVERSIONS) | set(EQUIVALENT_UNITS) <= set(EXPECTED_UNITS)
    for code, unit in EXPECTED_UNITS.items():
        result = normalize_observation_value(code, "6.0", unit, "numeric")
        assert (result.value_num, result.unit, result.rules) == (6.0, unit, ())


def test_unknown_lab_code_keeps_unit_and_is_flagged(tmp_path: Path) -> None:
    result = normalize_observation_value("9999-9", "1.5", "widgets", "numeric")
    assert (result.value_num, result.unit) == (1.5, "widgets")
    data = _write_data(
        tmp_path / "data",
        patients=["P1,1980-01-01,,F"],
        observations=["2019-01-01,P1,9999-9,New lab,1.5,widgets,numeric"],
    )
    stats = _run(data, tmp_path / "out").stats[3]
    assert (stats.rows_kept, stats.flags["unknown_lab_code"]) == (1, 1)


# --- 5 and 6. Unclosed quotes and byte order marks --------------------------


def test_unclosed_quote_rejects_only_its_own_line(tmp_path: Path) -> None:
    lines = [f"2019-01-{d:02d},,P1,1,Condition" for d in range(1, 21)]
    lines[4] = '2019-01-05,,P1,1,"Condition'
    lines[9] = '2019-01-10,,P1,1,"Quoted, with comma"'
    data = _write_data(tmp_path / "data", patients=["P1,1980-01-01,,F"], conditions=lines)

    rows = list(iter_csv_rows(data, "conditions.csv"))
    assert [r.row_number for r in rows] == list(range(2, 22))
    assert [r.row_number for r in rows if r.malformed] == [6]
    assert rows[9].values is not None and rows[9].values["DESCRIPTION"] == "Quoted, with comma"

    stats = _run(data, tmp_path / "out").stats[1]
    assert (stats.rows_read, stats.rows_kept, stats.rows_rejected) == (20, 19, 1)


def test_files_with_a_bom_are_accepted(tmp_path: Path) -> None:
    data = _write_data(
        tmp_path / "data",
        encoding="utf-8-sig",
        patients=["P1,1980-01-01,,F"],
        conditions=["2019-01-01,,P1,1,Condition"],
    )
    assert [s.rows_kept for s in _run(data, tmp_path / "out").stats] == [1, 1, 0, 0]


# --- 7. Blank TYPE ----------------------------------------------------------


def test_blank_type_with_numeric_value_is_stored_as_number() -> None:
    result = normalize_observation_value("4548-4", "6.5", "%", "")
    assert (result.value_num, result.value_text, result.unit) == (6.5, None, "%")
    assert result.rules == ("type_inferred",)
    # The normal numeric checks still apply.
    assert normalize_observation_value("4548-4", "6.5", "mg/dL", " ").reject_reason == "unknown_unit"
    # Text stays text, including words that Python's float() would accept.
    for word in ("Never smoker", "nan", "inf"):
        text = normalize_observation_value("72166-2", word, "", "")
        assert (text.value_num, text.value_text) == (None, word)


# --- 8. Drug names ----------------------------------------------------------


@pytest.mark.parametrize(
    ("description", "ingredients"),
    [
        ("Glucophage 500 MG", ("metformin",)),
        ("GLUCOPHAGE XR 750 MG Oral Tablet", ("metformin",)),
        ("Janumet 50/1000", ("sitagliptin", "metformin")),
        ("Metformin HCl 500 MG Oral Tablet", ("metformin",)),
    ],
)
def test_metformin_brands_map_to_metformin(description: str, ingredients: tuple[str, ...]) -> None:
    assert normalize_medication(description) == (" / ".join(ingredients), ingredients, True)


def test_unrecognised_drug_is_kept_under_cleaned_name_and_flagged(tmp_path: Path) -> None:
    assert normalize_medication("Zzyzxol 10 MG Oral Tablet") == ("zzyzxol", ("zzyzxol",), False)
    # An unknown partner drug must not hide the metformin.
    _, ingredients, mapped = normalize_medication("Metformin 500 MG / Zzyzxol 5 MG Oral Tablet")
    assert ingredients == ("metformin", "zzyzxol") and mapped is False

    data = _write_data(
        tmp_path / "data",
        patients=["P1,1980-01-01,,F"],
        medications=["2019-01-01,,P1,1,Zzyzxol 10 MG Oral Tablet"],
    )
    _run(data, tmp_path / "out")
    report = _rows(tmp_path / "out", "SELECT rows_affected FROM run_report WHERE rule = 'unmapped_drug'")
    assert report == [(1,)]


# --- 11. Minor findings -----------------------------------------------------


def test_every_drug_in_the_catalog_can_be_queried(tmp_path: Path) -> None:
    assert fallback_drug_name("", "556") == "unmapped 556"
    people = [f"P{i}" for i in range(10)]
    descriptions = ["", "???", "Odd_name 5 MG", "Long" * 60]
    data = _write_data(
        tmp_path / "data",
        patients=[f"{p},1980-01-01,,F" for p in people],
        medications=[
            f"2019-01-01,,{p},{code},{text}" for p in people for code, text in enumerate(descriptions, 556)
        ],
    )
    _run(data, tmp_path / "out")
    client = TestClient(create_app(tmp_path / "out"))
    drugs = client.get("/api/catalog").json()["drugs"]
    assert len(drugs) == len(descriptions)
    for drug in drugs:
        resp = client.post("/api/query/count", json={"drug": drug["name"]})
        assert resp.json() == {"status": "ok", "count": 10}, drug["name"]


def test_repeated_patient_id_with_other_details_is_not_called_a_duplicate(tmp_path: Path) -> None:
    data = _write_data(
        tmp_path / "data",
        patients=["P1,1980-01-01,,F", "P1,1980-01-01,,F", "P1,1991-01-01,,M"],
    )
    stats = _run(data, tmp_path / "out").stats[0]
    assert (stats.rows_kept, stats.rows_removed, stats.rows_rejected) == (1, 1, 1)
    assert stats.reasons == {"duplicate_row": 1, "conflicting_patient": 1}
    assert _rows(tmp_path / "out", "SELECT sex FROM patients") == [("F",)]


def test_locked_store_gives_clear_error_and_leaves_no_temp_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _write_data(tmp_path / "data", patients=["P1,1980-01-01,,F"])
    out = tmp_path / "out"

    def locked(_self: Path, _target: Path) -> Path:
        raise PermissionError("locked")

    monkeypatch.setattr(Path, "replace", locked)
    assert main(["run", "--data", str(data), "--out", str(out)]) == 1
    assert "open in another program" in capsys.readouterr().err
    assert list(out.glob("*.tmp")) == []


def _raw_identifiers() -> set[str]:
    """Every raw ID, name, address, ID number and encounter ID in the made-up fixtures."""
    dropped = {"Id", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "BIRTHPLACE", "ADDRESS", "CITY",
               "COUNTY", "ZIP", "PATIENT", "ENCOUNTER"}
    values: set[str] = set()
    for path in FIXTURES_DIR.glob("*.csv"):
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                values.update(v for k, v in row.items() if k in dropped and v)
    return values


def test_no_raw_identifier_in_any_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Search the store, output files, terminal text and every API response."""
    monkeypatch.setenv("CLINVEIL_SECRET", "leak-test-secret")
    out = tmp_path / "out"
    outputs: dict[str, str] = {}
    assert main(["run", "--data", str(FIXTURES_DIR), "--out", str(out)]) == 0
    main(["answer", "--out", str(out)])
    assert main(["break", "--out", str(out)]) == 0
    captured = capsys.readouterr()
    outputs["terminal"] = captured.out + captured.err

    for (table,) in _rows(out, "SELECT table_name FROM information_schema.tables"):
        outputs[f"table {table}"] = str(_rows(out, f"SELECT * FROM {table}"))
    for path in out.iterdir():
        outputs[f"file {path.name}"] = path.read_bytes().decode("latin-1")

    client = TestClient(create_app(out))
    for url in ("health", "catalog", "research-question", "quality", "bad-inputs"):
        outputs[url] = client.get(f"/api/{url}").text
    outputs["query"] = client.post("/api/query/count", json={"drug": "metformin"}).text

    identifiers = _raw_identifiers()
    assert {"TEST-P-001", "AliceFake", "000-00-0001", "ENC-20"} <= identifiers
    for place, text in outputs.items():
        # Report how many leaked, not the values.
        assert sum(value in text for value in identifiers) == 0, f"raw identifier in {place}"
