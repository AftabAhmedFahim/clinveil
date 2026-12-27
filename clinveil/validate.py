"""Validation rules and per-file accounting for ClinVeil ingestion.

Rejections contain only (file, row_number, reason, pid) — never raw row values.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from clinveil.config import (
    CHANGE_BLANK_TO_NULL,
    CHANGE_DATE_FORMAT,
    CHANGE_DRUG_NAME,
    FLAG_AFTER_DEATH,
    FLAG_INVALID_DEATH_DATE,
    FLAG_INVALID_STOP,
    FLAG_STOP_BEFORE_START,
    NORMALIZATION_RULES,
    REASON_CONFLICTING_PATIENT,
    REASON_DATE_OUT_OF_RANGE,
    REASON_DUPLICATE_ROW,
    REASON_INVALID_DATE,
    REASON_MALFORMED_ROW,
    REASON_MISSING_REQUIRED,
    REASON_UNKNOWN_PATIENT,
)
from clinveil.ingest import CsvRow
from clinveil.normalize import (
    completed_years,
    fallback_drug_name,
    format_date,
    normalize_medication,
    normalize_observation_value,
    parse_date,
)
from clinveil.privacy import patient_date_offset, pseudonymize

RejectionRow = tuple[str, int, str, str | None]


@dataclass
class PatientInfo:
    """In-memory birth, death, and date-shift offset indexed by pseudonym."""

    birth_date: date
    death_date: date | None
    offset_days: int = 0


@dataclass
class FileStats:
    """Accounting counts for one ingested CSV file."""

    file: str
    rows_read: int = 0
    rows_kept: int = 0
    rows_rejected: int = 0
    rows_removed: int = 0
    reasons: Counter[str] = field(default_factory=Counter)
    flags: Counter[str] = field(default_factory=Counter)
    changes: Counter[str] = field(default_factory=Counter)

    def reject(self, reason: str) -> None:
        self.rows_rejected += 1
        self.reasons[reason] += 1

    def remove_duplicate(self) -> None:
        self.rows_removed += 1
        self.reasons[REASON_DUPLICATE_ROW] += 1

    def keep(self) -> None:
        self.rows_kept += 1

    def flag(self, code: str) -> None:
        self.flags[code] += 1

    def change(self, rule: str) -> None:
        """Count one kept row whose value was rewritten by a normalization rule."""
        self.changes[rule] += 1

    def record_formatting(
        self, dates: list[tuple[str, date | None]], optional: list[str]
    ) -> None:
        """Count a kept row whose dates were reformatted or whose blanks became NULL."""
        if any(parsed is not None and raw != format_date(parsed) for raw, parsed in dates):
            self.change(CHANGE_DATE_FORMAT)
        if not all(optional):
            self.change(CHANGE_BLANK_TO_NULL)

    def check_totals(self) -> None:
        """Raise ValueError if rows read do not equal kept + rejected + removed."""
        accounted = self.rows_kept + self.rows_rejected + self.rows_removed
        if self.rows_read != accounted:
            raise ValueError(
                f"{self.file}: row count mismatch: read={self.rows_read}, "
                f"kept+rejected+removed={accounted}"
            )


def _check_malformed_or_dup(row: CsvRow, stats: FileStats, rejections: list[RejectionRow]) -> bool:
    """Handle malformed and exact-duplicate rows. Returns True if already handled."""
    stats.rows_read += 1
    if row.malformed:
        stats.reject(REASON_MALFORMED_ROW)
        rejections.append((stats.file, row.row_number, REASON_MALFORMED_ROW, None))
        return True
    if row.duplicate:
        stats.remove_duplicate()
        rejections.append((stats.file, row.row_number, REASON_DUPLICATE_ROW, None))
        return True
    return False


def validate_patient_row(
    row: CsvRow,
    secret: bytes,
    run_date: date,
    known_patients: dict[str, PatientInfo],
    stats: FileStats,
    rejections: list[RejectionRow],
) -> tuple[str, str, str | None, str | None] | None:
    """Validate and de-identify one patients.csv row."""
    if _check_malformed_or_dup(row, stats, rejections):
        return None
    assert row.values is not None

    raw_id = row.values["Id"].strip()
    pid = pseudonymize(raw_id, secret) or None
    raw_birth = row.values["BIRTHDATE"].strip()
    raw_death = row.values["DEATHDATE"].strip()
    sex = row.values["GENDER"].strip() or None

    if not raw_id or not raw_birth:
        stats.reject(REASON_MISSING_REQUIRED)
        rejections.append((stats.file, row.row_number, REASON_MISSING_REQUIRED, pid))
        return None

    birth = parse_date(raw_birth)
    if birth is None:
        stats.reject(REASON_INVALID_DATE)
        rejections.append((stats.file, row.row_number, REASON_INVALID_DATE, pid))
        return None
    if birth > run_date:
        stats.reject(REASON_DATE_OUT_OF_RANGE)
        rejections.append((stats.file, row.row_number, REASON_DATE_OUT_OF_RANGE, pid))
        return None

    death: date | None = None
    invalid_death = False
    if raw_death:
        parsed_death = parse_date(raw_death)
        if parsed_death is None or parsed_death < birth or parsed_death > run_date:
            invalid_death = True
        else:
            death = parsed_death

    assert pid is not None
    if pid in known_patients:
        # Exact repeats were removed earlier, so this row disagrees with the one we kept.
        stats.reject(REASON_CONFLICTING_PATIENT)
        rejections.append((stats.file, row.row_number, REASON_CONFLICTING_PATIENT, pid))
        return None

    if invalid_death:
        stats.flag(FLAG_INVALID_DEATH_DATE)

    known_patients[pid] = PatientInfo(
        birth_date=birth,
        death_date=death,
        offset_days=patient_date_offset(raw_id, secret),
    )
    stats.record_formatting([(raw_birth, birth), (raw_death, death)], [raw_death, sex or ""])
    stats.keep()
    return (pid, format_date(birth), format_date(death) if death else None, sex)


def _validate_event_dates(
    raw_start: str,
    raw_stop: str,
    patient: PatientInfo,
    run_date: date,
) -> tuple[date | None, date | None, str | None, bool, bool, bool]:
    """Validate START and optional STOP dates against birth, death, and run_date.

    Returns `(start, stop, reject_reason, after_death, stop_before_start, invalid_stop)`.
    When STOP is unreadable, before birth, after run_date, or earlier than START,
    the row is kept with `stop=None` and flagged.
    """
    start = parse_date(raw_start)
    if start is None:
        return None, None, REASON_INVALID_DATE, False, False, False
    if start < patient.birth_date or start > run_date:
        return None, None, REASON_DATE_OUT_OF_RANGE, False, False, False

    stop: date | None = None
    stop_before_start = False
    invalid_stop = False
    if raw_stop:
        parsed_stop = parse_date(raw_stop)
        if parsed_stop is None or parsed_stop < patient.birth_date or parsed_stop > run_date:
            invalid_stop = True
        elif parsed_stop < start:
            stop_before_start = True
        else:
            stop = parsed_stop

    after_death = False
    if patient.death_date is not None:
        if start > patient.death_date or (stop is not None and stop > patient.death_date):
            after_death = True
    return start, stop, None, after_death, stop_before_start, invalid_stop


def validate_condition_row(
    row: CsvRow,
    secret: bytes,
    run_date: date,
    known_patients: dict[str, PatientInfo],
    stats: FileStats,
    rejections: list[RejectionRow],
) -> tuple[str, str, str | None, str, str | None] | None:
    """Validate and de-identify one conditions.csv row."""
    if _check_malformed_or_dup(row, stats, rejections):
        return None
    assert row.values is not None

    raw_patient = row.values["PATIENT"].strip()
    pid = pseudonymize(raw_patient, secret) or None
    code = row.values["CODE"].strip()
    raw_start = row.values["START"].strip()
    raw_stop = row.values["STOP"].strip()
    description = row.values["DESCRIPTION"].strip() or None

    if not raw_patient or not code or not raw_start:
        stats.reject(REASON_MISSING_REQUIRED)
        rejections.append((stats.file, row.row_number, REASON_MISSING_REQUIRED, pid))
        return None

    patient = known_patients.get(pid or "")
    if patient is None:
        stats.reject(REASON_UNKNOWN_PATIENT)
        rejections.append((stats.file, row.row_number, REASON_UNKNOWN_PATIENT, pid))
        return None

    start, stop, err, after_death, stop_before_start, invalid_stop = _validate_event_dates(
        raw_start, raw_stop, patient, run_date
    )
    if err is not None or start is None:
        stats.reject(err or REASON_INVALID_DATE)
        rejections.append((stats.file, row.row_number, err or REASON_INVALID_DATE, pid))
        return None

    if invalid_stop:
        stats.flag(FLAG_INVALID_STOP)
    if stop_before_start:
        stats.flag(FLAG_STOP_BEFORE_START)
    if after_death:
        stats.flag(FLAG_AFTER_DEATH)

    assert pid is not None
    stats.record_formatting([(raw_start, start), (raw_stop, stop)], [raw_stop, description or ""])
    stats.keep()
    return (pid, code, description, format_date(start), format_date(stop) if stop else None)


def validate_medication_row(
    row: CsvRow,
    secret: bytes,
    run_date: date,
    known_patients: dict[str, PatientInfo],
    stats: FileStats,
    rejections: list[RejectionRow],
    unmapped_descriptions: Counter[str],
) -> tuple[tuple[str, str, str, str, str | None, int], list[tuple[str, str, str, int]]] | None:
    """Validate, de-identify, and normalize one medications.csv row.

    Returns `(medication_tuple, ingredient_tuples)` or None if rejected/removed.
    """
    if _check_malformed_or_dup(row, stats, rejections):
        return None
    assert row.values is not None

    raw_patient = row.values["PATIENT"].strip()
    pid = pseudonymize(raw_patient, secret) or None
    code = row.values["CODE"].strip()
    raw_start = row.values["START"].strip()
    raw_stop = row.values["STOP"].strip()
    description = row.values["DESCRIPTION"].strip()

    if not raw_patient or not code or not raw_start:
        stats.reject(REASON_MISSING_REQUIRED)
        rejections.append((stats.file, row.row_number, REASON_MISSING_REQUIRED, pid))
        return None

    patient = known_patients.get(pid or "")
    if patient is None:
        stats.reject(REASON_UNKNOWN_PATIENT)
        rejections.append((stats.file, row.row_number, REASON_UNKNOWN_PATIENT, pid))
        return None

    start, stop, err, after_death, stop_before_start, invalid_stop = _validate_event_dates(
        raw_start, raw_stop, patient, run_date
    )
    if err is not None or start is None:
        stats.reject(err or REASON_INVALID_DATE)
        rejections.append((stats.file, row.row_number, err or REASON_INVALID_DATE, pid))
        return None

    generic_name, ingredients, mapped_ok = normalize_medication(description)
    if not mapped_ok:
        unmapped_descriptions[description or "<BLANK>"] += 1
    elif generic_name != description:
        stats.change(CHANGE_DRUG_NAME)
    if not ingredients:
        generic_name = fallback_drug_name(description, code)
        ingredients = (generic_name,)

    if invalid_stop:
        stats.flag(FLAG_INVALID_STOP)
    if stop_before_start:
        stats.flag(FLAG_STOP_BEFORE_START)
    if after_death:
        stats.flag(FLAG_AFTER_DEATH)

    assert pid is not None
    age = completed_years(patient.birth_date, start)
    start_str = format_date(start)
    stop_str = format_date(stop) if stop else None
    med_row = (pid, code, generic_name, start_str, stop_str, age)
    ing_rows = [(pid, ing, start_str, age) for ing in ingredients]
    stats.record_formatting([(raw_start, start), (raw_stop, stop)], [raw_stop])
    stats.keep()
    return med_row, ing_rows


def validate_observation_row(
    row: CsvRow,
    secret: bytes,
    run_date: date,
    known_patients: dict[str, PatientInfo],
    stats: FileStats,
    rejections: list[RejectionRow],
) -> tuple[str, str, str | None, str, float | None, str | None, str | None] | None:
    """Validate, de-identify, and normalize one observations.csv row."""
    if _check_malformed_or_dup(row, stats, rejections):
        return None
    assert row.values is not None

    raw_patient = row.values["PATIENT"].strip()
    pid = pseudonymize(raw_patient, secret) or None
    code = row.values["CODE"].strip()
    raw_date = row.values["DATE"].strip()
    description = row.values["DESCRIPTION"].strip() or None
    raw_value = row.values["VALUE"].strip()
    raw_units = row.values["UNITS"].strip()
    raw_type = row.values["TYPE"].strip()

    if not raw_patient or not code or not raw_date:
        stats.reject(REASON_MISSING_REQUIRED)
        rejections.append((stats.file, row.row_number, REASON_MISSING_REQUIRED, pid))
        return None

    patient = known_patients.get(pid or "")
    if patient is None:
        stats.reject(REASON_UNKNOWN_PATIENT)
        rejections.append((stats.file, row.row_number, REASON_UNKNOWN_PATIENT, pid))
        return None

    obs_date = parse_date(raw_date)
    if obs_date is None:
        stats.reject(REASON_INVALID_DATE)
        rejections.append((stats.file, row.row_number, REASON_INVALID_DATE, pid))
        return None
    if obs_date < patient.birth_date or obs_date > run_date:
        stats.reject(REASON_DATE_OUT_OF_RANGE)
        rejections.append((stats.file, row.row_number, REASON_DATE_OUT_OF_RANGE, pid))
        return None

    value_num, value_text, unit, err, rules = normalize_observation_value(
        code, raw_value, raw_units, raw_type
    )
    if err is not None:
        stats.reject(err)
        rejections.append((stats.file, row.row_number, err, pid))
        return None

    if patient.death_date is not None and obs_date > patient.death_date:
        stats.flag(FLAG_AFTER_DEATH)

    for rule in rules:
        if rule in NORMALIZATION_RULES[stats.file]:
            stats.change(rule)
        else:
            stats.flag(rule)

    assert pid is not None
    stats.record_formatting([(raw_date, obs_date)], [description or "", raw_value, raw_units])
    stats.keep()
    return (pid, code, description, format_date(obs_date), value_num, value_text, unit)
