"""DuckDB clean store schema and pipeline runner.

Raw CSV data is processed strictly in memory; only clean, de-identified rows
(with HMAC pseudonyms and allowlisted columns) are written to DuckDB.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from clinveil.config import DEFAULT_DB_NAME
from clinveil.ingest import iter_csv_rows
from clinveil.privacy import load_or_create_secret
from clinveil.report import build_run_report_rows
from clinveil.validate import (
    FileStats,
    PatientInfo,
    RejectionRow,
    validate_condition_row,
    validate_medication_row,
    validate_observation_row,
    validate_patient_row,
)

BATCH_SIZE = 50_000

SCHEMA_SQL = """
CREATE TABLE patients (
    pid VARCHAR NOT NULL,
    birth_date DATE NOT NULL,
    death_date DATE,
    sex VARCHAR
);

CREATE TABLE conditions (
    pid VARCHAR NOT NULL,
    code VARCHAR NOT NULL,
    description VARCHAR,
    start_date DATE NOT NULL,
    stop_date DATE
);

CREATE TABLE medications (
    pid VARCHAR NOT NULL,
    code VARCHAR NOT NULL,
    generic_name VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    stop_date DATE,
    age_at_start INTEGER NOT NULL
);

CREATE TABLE medication_ingredients (
    pid VARCHAR NOT NULL,
    ingredient VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    age_at_start INTEGER NOT NULL
);

CREATE TABLE observations (
    pid VARCHAR NOT NULL,
    code VARCHAR NOT NULL,
    description VARCHAR,
    obs_date DATE NOT NULL,
    value_num DOUBLE,
    value_text VARCHAR,
    unit VARCHAR
);

CREATE TABLE rejections (
    file VARCHAR NOT NULL,
    row_number INTEGER NOT NULL,
    reason VARCHAR NOT NULL,
    pid VARCHAR
);

CREATE TABLE run_report (
    rule VARCHAR NOT NULL,
    file VARCHAR NOT NULL,
    rows_affected INTEGER NOT NULL
);
"""


@dataclass(frozen=True)
class PipelineResult:
    """Summary returned after a pipeline run finishes."""

    db_path: Path
    stats: list[FileStats]
    unmapped_descriptions: Counter[str]


def _flush_batch(con: duckdb.DuckDBPyConnection, table: str, batch: list[Any]) -> None:
    """Bulk-append a batch of tuples into `table` and clear the batch list."""
    if not batch:
        return
    appender = con.appender(table)
    appender.append_rows(batch)
    appender.flush()
    del appender
    batch.clear()


def run_pipeline(
    data_dir: Path,
    out_dir: Path,
    run_date: date | None = None,
) -> PipelineResult:
    """Ingest, validate, normalize, pseudonymize, and write clean DuckDB store.

    Builds the database in a temporary file and atomically replaces the target
    only after all four CSV files pass accounting checks.
    """
    effective_run_date = run_date or date.today()
    out_dir.mkdir(parents=True, exist_ok=True)
    secret = load_or_create_secret(out_dir)

    db_path = out_dir / DEFAULT_DB_NAME
    tmp_db_path = out_dir / f"{DEFAULT_DB_NAME}.tmp"
    if tmp_db_path.exists():
        tmp_db_path.unlink()

    known_patients: dict[str, PatientInfo] = {}
    rejections: list[RejectionRow] = []
    unmapped_descriptions: Counter[str] = Counter()

    patients_stats = FileStats("patients.csv")
    conditions_stats = FileStats("conditions.csv")
    medications_stats = FileStats("medications.csv")
    observations_stats = FileStats("observations.csv")

    con = duckdb.connect(str(tmp_db_path))
    try:
        con.execute(SCHEMA_SQL)

        # 1. Patients (must load first so other files can validate known patients)
        batch: list[Any] = []
        for row in iter_csv_rows(data_dir, "patients.csv"):
            clean = validate_patient_row(
                row, secret, effective_run_date, known_patients, patients_stats, rejections
            )
            if clean is not None:
                batch.append(clean)
                if len(batch) >= BATCH_SIZE:
                    _flush_batch(con, "patients", batch)
        _flush_batch(con, "patients", batch)
        patients_stats.check_totals()

        # 2. Conditions
        for row in iter_csv_rows(data_dir, "conditions.csv"):
            clean = validate_condition_row(
                row, secret, effective_run_date, known_patients, conditions_stats, rejections
            )
            if clean is not None:
                batch.append(clean)
                if len(batch) >= BATCH_SIZE:
                    _flush_batch(con, "conditions", batch)
        _flush_batch(con, "conditions", batch)
        conditions_stats.check_totals()

        # 3. Medications + ingredients
        ing_batch: list[Any] = []
        for row in iter_csv_rows(data_dir, "medications.csv"):
            result = validate_medication_row(
                row,
                secret,
                effective_run_date,
                known_patients,
                medications_stats,
                rejections,
                unmapped_descriptions,
            )
            if result is not None:
                med_row, ing_rows = result
                batch.append(med_row)
                ing_batch.extend(ing_rows)
                if len(batch) >= BATCH_SIZE:
                    _flush_batch(con, "medications", batch)
                if len(ing_batch) >= BATCH_SIZE:
                    _flush_batch(con, "medication_ingredients", ing_batch)
        _flush_batch(con, "medications", batch)
        _flush_batch(con, "medication_ingredients", ing_batch)
        medications_stats.check_totals()

        # 4. Observations
        for row in iter_csv_rows(data_dir, "observations.csv"):
            clean = validate_observation_row(
                row, secret, effective_run_date, known_patients, observations_stats, rejections
            )
            if clean is not None:
                batch.append(clean)
                if len(batch) >= BATCH_SIZE:
                    _flush_batch(con, "observations", batch)
        _flush_batch(con, "observations", batch)
        observations_stats.check_totals()

        # 5. Rejection log and run report
        all_stats = [patients_stats, conditions_stats, medications_stats, observations_stats]
        report_rows = build_run_report_rows(all_stats, unmapped_descriptions)
        _flush_batch(con, "rejections", rejections)
        _flush_batch(con, "run_report", report_rows)
    except Exception:
        con.close()
        if tmp_db_path.exists():
            tmp_db_path.unlink()
        raise
    else:
        con.close()

    tmp_db_path.replace(db_path)
    return PipelineResult(
        db_path=db_path,
        stats=all_stats,
        unmapped_descriptions=unmapped_descriptions,
    )
