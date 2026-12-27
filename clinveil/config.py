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
REASON_UNKNOWN_UNIT = "unknown_unit"
REASON_IMPLAUSIBLE_VALUE = "implausible_value"

# Non-reject flag codes recorded in run_report.
FLAG_AFTER_DEATH = "after_death"
FLAG_STOP_BEFORE_START = "stop_before_start"
FLAG_INVALID_STOP = "invalid_stop"
FLAG_INVALID_DEATH_DATE = "invalid_death_date"
FLAG_UNMAPPED_DRUG = "unmapped_drug"
FLAG_DATE_SHIFT_ENABLED = "date_shift_enabled"
FLAG_DATE_SHIFT_MATCHED = "date_shift_matched"
