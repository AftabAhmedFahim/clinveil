"""DuckDB clean store schema and pipeline runner.

Raw CSV data and pre-shift dates are processed strictly in memory.
When date shifting is enabled (the default), NO original dates touch disk.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from clinveil.config import (
    DEFAULT_DB_NAME,
    FLAG_DATE_SHIFT_ENABLED,
    FLAG_DATE_SHIFT_MATCHED,
)
from clinveil.ingest import iter_csv_rows
from clinveil.privacy import load_or_create_secret
from clinveil.queries import count_research_question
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
    shifted: bool
    date_shift_matched: bool | None


def _flush_batch(con: duckdb.DuckDBPyConnection, table: str, batch: list[Any]) -> None:
    """Bulk-append a batch of tuples into `table` and clear the batch list."""
    if not batch:
        return
    appender = con.appender(table)
    appender.append_rows(batch)
    appender.flush()
    del appender
    batch.clear()


def apply_date_shift(
    con: duckdb.DuckDBPyConnection,
    known_patients: dict[str, PatientInfo],
) -> None:
    """Shift all date columns in `con` using each patient's HMAC offset.

    Leaves `age_at_start` untouched so birthday/leap-day crossings cannot alter age.
    Drops the temporary offset table immediately after shifting.
    """
    con.execute("CREATE TEMP TABLE _date_offsets (pid VARCHAR NOT NULL, offset_days INTEGER NOT NULL)")
    offset_rows = [(pid, info.offset_days) for pid, info in known_patients.items()]
    if offset_rows:
        appender = con.appender("_date_offsets")
        appender.append_rows(offset_rows)
        appender.flush()
        del appender

    con.execute(
        """
        UPDATE patients
        SET birth_date = patients.birth_date + o.offset_days,
            death_date = patients.death_date + o.offset_days
        FROM _date_offsets o
        WHERE patients.pid = o.pid
        """
    )
    con.execute(
        """
        UPDATE conditions
        SET start_date = conditions.start_date + o.offset_days,
            stop_date = conditions.stop_date + o.offset_days
        FROM _date_offsets o
        WHERE conditions.pid = o.pid
        """
    )
    con.execute(
        """
        UPDATE medications
        SET start_date = medications.start_date + o.offset_days,
            stop_date = medications.stop_date + o.offset_days
        FROM _date_offsets o
        WHERE medications.pid = o.pid
        """
    )
    con.execute(
        """
        UPDATE medication_ingredients
        SET start_date = medication_ingredients.start_date + o.offset_days
        FROM _date_offsets o
        WHERE medication_ingredients.pid = o.pid
        """
    )
    con.execute(
        """
        UPDATE observations
        SET obs_date = observations.obs_date + o.offset_days
        FROM _date_offsets o
        WHERE observations.pid = o.pid
        """
    )
    con.execute("DROP TABLE _date_offsets")


def _export_memory_to_disk(con: duckdb.DuckDBPyConnection, db_path: Path) -> None:
    """Atomically write the in-memory DuckDB store to `db_path`."""
    tmp_db_path = db_path.parent / f"{db_path.name}.tmp"
    if tmp_db_path.exists():
        tmp_db_path.unlink()
    escaped = tmp_db_path.as_posix().replace("'", "''")
    try:
        con.execute(f"ATTACH '{escaped}' AS out_db")
        con.execute("COPY FROM DATABASE memory TO out_db")
        con.execute("DETACH out_db")
    except Exception:
        if tmp_db_path.exists():
            tmp_db_path.unlink()
        raise
    try:
        tmp_db_path.replace(db_path)
    except PermissionError as exc:
        tmp_db_path.unlink(missing_ok=True)
        raise PermissionError(
            f"{db_path.name} is open in another program. Close it (for example, stop "
            "`python -m clinveil serve`) and run again. The previous store was not changed."
        ) from exc


def run_pipeline(
    data_dir: Path,
    out_dir: Path,
    run_date: date | None = None,
    shift: bool = True,
) -> PipelineResult:
    """Ingest, validate, normalize, pseudonymize, optionally date-shift, and store.

    All validation, `age_at_start` computation, and pre/post-shift comparison
    happen in `:memory:` so no original dates touch disk when `shift=True`.
    """
    effective_run_date = run_date or date.today()
    out_dir.mkdir(parents=True, exist_ok=True)
    secret = load_or_create_secret(out_dir)
    db_path = out_dir / DEFAULT_DB_NAME

    known_patients: dict[str, PatientInfo] = {}
    rejections: list[RejectionRow] = []
    unmapped_descriptions: Counter[str] = Counter()

    patients_stats = FileStats("patients.csv")
    conditions_stats = FileStats("conditions.csv")
    medications_stats = FileStats("medications.csv")
    observations_stats = FileStats("observations.csv")

    con = duckdb.connect(":memory:")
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

        # 3. Medications + ingredients (age_at_start already computed from original dates)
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

        # 5. Date shifting and pre/post-shift research answer verification (in memory)
        date_shift_matched: bool | None = None
        if shift:
            answer_before = count_research_question(con)
            apply_date_shift(con, known_patients)
            answer_after = count_research_question(con)
            if answer_before != answer_after:
                raise ValueError(
                    "Date shift check failed: research answer changed after shifting dates."
                )
            date_shift_matched = True

        # 6. Rejection log and run report
        all_stats = [patients_stats, conditions_stats, medications_stats, observations_stats]
        report_rows = build_run_report_rows(all_stats, unmapped_descriptions)
        report_rows.append((FLAG_DATE_SHIFT_ENABLED, "pipeline", 1 if shift else 0))
        if date_shift_matched is not None:
            report_rows.append((FLAG_DATE_SHIFT_MATCHED, "pipeline", 1 if date_shift_matched else 0))
        _flush_batch(con, "rejections", rejections)
        _flush_batch(con, "run_report", report_rows)

        # 7. Write final clean (and shifted, if enabled) store to disk atomically
        _export_memory_to_disk(con, db_path)
    finally:
        con.close()

    return PipelineResult(
        db_path=db_path,
        stats=all_stats,
        unmapped_descriptions=unmapped_descriptions,
        shifted=shift,
        date_shift_matched=date_shift_matched,
    )
