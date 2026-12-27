"""Shared paths, column contracts, reason codes, and settings for ClinVeil."""

from pathlib import Path

DEFAULT_OUT_DIR = Path("build")
DEFAULT_DB_NAME = "clinveil.duckdb"
DEFAULT_SECRET_FILENAME = ".clinveil_secret"
SECRET_ENV_VAR = "CLINVEIL_SECRET"
MIN_ALLOWED_COUNT = 10

# Allowlisted raw input columns per file.
# Unlisted columns (names, SSN, address, encounter IDs, costs, etc.) are dropped.
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "patients.csv": ("Id", "BIRTHDATE", "DEATHDATE", "GENDER"),
    "conditions.csv": ("START", "STOP", "PATIENT", "CODE", "DESCRIPTION"),
    "medications.csv": ("START", "STOP", "PATIENT", "CODE", "DESCRIPTION"),
    "observations.csv": ("DATE", "PATIENT", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"),
}

# Rejection and removal reason codes (ARCHITECTURE.md).
REASON_MALFORMED_ROW = "malformed_row"
REASON_DUPLICATE_ROW = "duplicate_row"
REASON_MISSING_REQUIRED = "missing_required"
REASON_INVALID_DATE = "invalid_date"
REASON_DATE_OUT_OF_RANGE = "date_out_of_range"
REASON_UNKNOWN_PATIENT = "unknown_patient"
REASON_CONFLICTING_PATIENT = "conflicting_patient"
REASON_UNKNOWN_UNIT = "unknown_unit"
REASON_IMPLAUSIBLE_VALUE = "implausible_value"

# Non-reject flag codes recorded in run_report.
FLAG_AFTER_DEATH = "after_death"
FLAG_STOP_BEFORE_START = "stop_before_start"
FLAG_INVALID_STOP = "invalid_stop"
FLAG_INVALID_DEATH_DATE = "invalid_death_date"
FLAG_UNMAPPED_DRUG = "unmapped_drug"
FLAG_UNKNOWN_LAB_CODE = "unknown_lab_code"
FLAG_TYPE_INFERRED = "type_inferred"
FLAG_UNIT_RELABELLED = "unit_relabelled"
FLAG_UNIT_RESCALED = "unit_rescaled"
FLAG_DATE_SHIFT_ENABLED = "date_shift_enabled"
FLAG_DATE_SHIFT_MATCHED = "date_shift_matched"

# Rules that keep the row but mark it for attention.
FLAG_RULES: frozenset[str] = frozenset({
    FLAG_AFTER_DEATH,
    FLAG_STOP_BEFORE_START,
    FLAG_INVALID_STOP,
    FLAG_INVALID_DEATH_DATE,
    FLAG_UNMAPPED_DRUG,
    FLAG_UNKNOWN_LAB_CODE,
    FLAG_TYPE_INFERRED,
    FLAG_UNIT_RELABELLED,
    FLAG_UNIT_RESCALED,
})

# Rules that rewrite a value in a kept row.
CHANGE_DATE_FORMAT = "date_format"
CHANGE_BLANK_TO_NULL = "blank_to_null"
CHANGE_DRUG_NAME = "drug_name"
CHANGE_UNIT_RENAMED = "unit_renamed"
CHANGE_UNIT_CONVERTED = "unit_converted"
CHANGE_TEXT_UNIT_DROPPED = "text_unit_dropped"
CHANGE_WAVEFORM_DROPPED = "waveform_dropped"

# Normalization rules that apply to each file. All are reported, even when 0 rows changed.
NORMALIZATION_RULES: dict[str, tuple[str, ...]] = {
    "patients.csv": (CHANGE_DATE_FORMAT, CHANGE_BLANK_TO_NULL),
    "conditions.csv": (CHANGE_DATE_FORMAT, CHANGE_BLANK_TO_NULL),
    "medications.csv": (CHANGE_DATE_FORMAT, CHANGE_BLANK_TO_NULL, CHANGE_DRUG_NAME),
    "observations.csv": (
        CHANGE_DATE_FORMAT,
        CHANGE_BLANK_TO_NULL,
        CHANGE_UNIT_RENAMED,
        CHANGE_UNIT_CONVERTED,
        FLAG_UNIT_RELABELLED,
        FLAG_UNIT_RESCALED,
        CHANGE_TEXT_UNIT_DROPPED,
        CHANGE_WAVEFORM_DROPPED,
    ),
}

# One plain sentence per rule, shown by the CLI and the dashboard.
RULE_NOTES: dict[str, str] = {
    REASON_MALFORMED_ROW: "wrong column count or unclosed quote",
    REASON_DUPLICATE_ROW: "exact repeat of an earlier row",
    REASON_MISSING_REQUIRED: "required field is blank",
    REASON_INVALID_DATE: "impossible or unreadable date",
    REASON_DATE_OUT_OF_RANGE: "before birth or in the future",
    REASON_UNKNOWN_PATIENT: "patient not in patients.csv",
    REASON_CONFLICTING_PATIENT: "repeated patient ID with different details",
    REASON_UNKNOWN_UNIT: "unit not expected for this lab",
    REASON_IMPLAUSIBLE_VALUE: "not a number, or outside the possible range",
    FLAG_AFTER_DEATH: "dated after death, nothing changed",
    FLAG_STOP_BEFORE_START: "stop_date cleared",
    FLAG_INVALID_STOP: "stop_date cleared",
    FLAG_INVALID_DEATH_DATE: "death_date cleared",
    FLAG_UNMAPPED_DRUG: "drug name not recognised, cleaned name kept",
    FLAG_UNKNOWN_LAB_CODE: "lab not in our unit table, unit not checked",
    FLAG_TYPE_INFERRED: "blank TYPE read as numeric",
    FLAG_UNIT_RELABELLED: "globulin: g/L label read as g/dL, number kept (our inference)",
    FLAG_UNIT_RESCALED: "total protein: g/dL label read as g/L, number divided by 10 (our inference)",
    CHANGE_DATE_FORMAT: "timestamp written as YYYY-MM-DD",
    CHANGE_BLANK_TO_NULL: "blank optional field stored as NULL",
    CHANGE_DRUG_NAME: "description replaced by generic name",
    CHANGE_UNIT_RENAMED: "equivalent unit label, number kept",
    CHANGE_UNIT_CONVERTED: "number converted to the lab's expected unit",
    CHANGE_TEXT_UNIT_DROPPED: "unit removed from a text result",
    CHANGE_WAVEFORM_DROPPED: "ECG recording not stored, row kept",
}
