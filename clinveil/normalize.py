"""Normalization of dates, age, drug names/ingredients, and lab units."""

import math
import re
from datetime import date
from functools import lru_cache
from typing import NamedTuple

from clinveil.config import (
    CHANGE_TEXT_UNIT_DROPPED,
    CHANGE_UNIT_CONVERTED,
    CHANGE_UNIT_RENAMED,
    CHANGE_WAVEFORM_DROPPED,
    FLAG_TYPE_INFERRED,
    FLAG_UNIT_RELABELLED,
    FLAG_UNIT_RESCALED,
    FLAG_UNKNOWN_LAB_CODE,
    REASON_IMPLAUSIBLE_VALUE,
    REASON_MISSING_REQUIRED,
    REASON_UNKNOWN_UNIT,
)
from clinveil.reference import (
    BRAND_INGREDIENTS,
    EQUIVALENT_UNITS,
    EXPECTED_UNITS,
    GLOBULIN_LOINC,
    GLOBULIN_RELABEL_BELOW,
    KNOWN_INGREDIENTS,
    PLAUSIBLE_RANGES,
    TOTAL_PROTEIN_LOINC,
    TOTAL_PROTEIN_RESCALE_FROM,
    UNIT_CONVERSIONS,
    WAVEFORM_CODES,
)

MAX_DRUG_NAME_LENGTH = 100  # same limit as the query API

# Matches YYYY-MM-DD, optionally followed by a timestamp (no timezone conversion).
_DATE_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?$"
)

_BRACKET_BRAND_RE = re.compile(r"\[[^\]]*\]")
_PAREN_CONTENT_RE = re.compile(r"\([^)]*\)")
_LEADING_NDA_RE = re.compile(r"\bnda\d+\b", re.IGNORECASE)
_ABUSE_DET_RE = re.compile(r"\babuse-deterrent\b", re.IGNORECASE)
_VITAMIN_B12_RE = re.compile(r"\bvitamin\s+b\s*12\b", re.IGNORECASE)
_DOSE_UNIT_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s*per\s*\d+\s*hr)?\s*"
    r"(?:mg/ml|mg/hr|mg/actuat|unt/ml|mcg/ml|g/ml|mg|mcg|g|unt|iu|meq|%|hr|ml|l|actuat|day)\b",
    re.IGNORECASE,
)
_PER_HR_RE = re.compile(r"\bper\s+\d+\s*hr\b", re.IGNORECASE)
_STANDALONE_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_COMBO_SPLIT_RE = re.compile(r"\s+/\s+|(?<=[A-Za-z]{3})/(?=[A-Za-z]{3})")

_FORM_WORDS: frozenset[str] = frozenset({
    "oral", "tablet", "tablets", "capsule", "capsules", "extended", "delayed",
    "release", "chewable", "solution", "suspension", "injection", "injectable",
    "prefilled", "syringe", "auto-injector", "pen", "injector", "metered",
    "dose", "inhaler", "inhalant", "inhalation", "dry", "powder", "topical",
    "cream", "patch", "transdermal", "system", "implant", "intrauterine",
    "mucosal", "spray", "vaginal", "ring", "drug", "modified", "porcine",
    "macrocrystals", "pack", "day", "hr", "ml", "per", "regular",
})

# Trailing salt words stripped only when another ingredient token precedes them.
_SALT_SUFFIXES: frozenset[str] = frozenset({
    "hydrochloride", "hydrocholoride", "hydrobromide", "sodium", "potassium",
    "acetate", "bitartrate", "maleate", "succinate", "sulfate", "monohydrate",
    "bromide", "carbonate", "fumarate", "hcl",
})

# Pairs where stripping the trailing salt word breaks the drug name.
_KEEP_SALT_PAIRS: frozenset[tuple[str, str]] = frozenset({
    ("ferrous", "sulfate"),
})


def parse_date(raw: str) -> date | None:
    """Parse a YYYY-MM-DD date or ISO timestamp using its written calendar date.

    Never converts time zones. Returns None for unreadable or impossible dates.
    """
    cleaned = raw.strip()
    if not cleaned:
        return None
    match = _DATE_RE.match(cleaned)
    if not match:
        return None
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if match.group(4) is not None:
        hour, minute, second = int(match.group(4)), int(match.group(5)), int(match.group(6))
        if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def format_date(value: date) -> str:
    """Format a date as YYYY-MM-DD."""
    return value.isoformat()


def completed_years(birth_date: date, event_date: date) -> int:
    """Return age in completed years (18th birthday is 18; day before is 17)."""
    return event_date.year - birth_date.year - (
        (event_date.month, event_date.day) < (birth_date.month, birth_date.day)
    )


def _clean_ingredient(part: str) -> str:
    """Strip dose, route, form, and trailing salt words from one ingredient part."""
    text = part.lower().strip()
    text = _LEADING_NDA_RE.sub(" ", text)
    text = _ABUSE_DET_RE.sub(" ", text)
    text = _VITAMIN_B12_RE.sub("vitamin_b12", text)
    text = _DOSE_UNIT_RE.sub(" ", text)
    text = _PER_HR_RE.sub(" ", text)
    text = _STANDALONE_NUM_RE.sub(" ", text)
    text = re.sub(r"[^a-z0-9_\- ]+", " ", text)

    tokens = [tok for tok in text.split() if tok not in _FORM_WORDS]
    while len(tokens) > 1 and tokens[-1] in _SALT_SUFFIXES:
        if (tokens[-2], tokens[-1]) in _KEEP_SALT_PAIRS:
            break
        tokens.pop()

    # Keep canonical spacing for "vitamin b12".
    cleaned = " ".join(tokens).replace("_", " ").strip(" -")
    return cleaned[:MAX_DRUG_NAME_LENGTH].strip(" -")


def fallback_drug_name(description: str, code: str) -> str:
    """Name a drug that has no usable ingredient, using only characters the API accepts."""
    for text in (description, f"unmapped {code}"):
        name = " ".join(re.sub(r"[^a-z0-9\-]+", " ", text.lower()).split())
        name = name[:MAX_DRUG_NAME_LENGTH].strip(" -")
        if name:
            return name
    return "unmapped"


@lru_cache(maxsize=4096)
def normalize_medication(description: str) -> tuple[str, tuple[str, ...], bool]:
    """Map a medication description to `(generic_name, ingredients, mapped_ok)`.

    Combination drugs retain every ingredient. Any description containing
    'metformin' (including unseen brands or combinations) always includes
    'metformin' in `ingredients`. `mapped_ok` is False when any ingredient is not
    a generic name we recognise; the cleaned name is still returned.
    """
    raw = description.strip()
    if not raw:
        return "", (), False

    lower_raw = raw.lower()
    has_metformin = "metformin" in lower_raw

    for brand_key, ingredients in BRAND_INGREDIENTS:
        if re.search(rf"\b{re.escape(brand_key)}\b", lower_raw):
            ings = list(ingredients)
            if has_metformin and "metformin" not in ings:
                ings.append("metformin")
            ings_tuple = tuple(ings)
            return " / ".join(ings_tuple), ings_tuple, True

    stripped = _BRACKET_BRAND_RE.sub(" ", raw)
    stripped = _PAREN_CONTENT_RE.sub(" ", stripped)
    parts = _COMBO_SPLIT_RE.split(stripped)

    ingredients_list: list[str] = []
    seen: set[str] = set()
    for part in parts:
        ing = _clean_ingredient(part)
        if ing and re.search(r"[a-z]", ing):
            if ing not in seen:
                seen.add(ing)
                ingredients_list.append(ing)

    if has_metformin and "metformin" not in seen:
        ingredients_list.append("metformin")

    if not ingredients_list:
        return "", (), False

    ingredients_tuple = tuple(ingredients_list)
    mapped_ok = all(name in KNOWN_INGREDIENTS for name in ingredients_tuple)
    return " / ".join(ingredients_tuple), ingredients_tuple, mapped_ok


class ObservationResult(NamedTuple):
    """A normalized value, or a reject reason. `rules` lists the rules that applied."""

    value_num: float | None
    value_text: str | None
    unit: str | None
    reject_reason: str | None
    rules: tuple[str, ...] = ()


def _rejected(reason: str) -> ObservationResult:
    return ObservationResult(None, None, None, reason)


def _parse_number(text: str) -> float | None:
    """Return a finite number, or None if the text is not one."""
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _to_expected_unit(
    code: str, value: float, unit: str
) -> tuple[float, str | None, str | None] | None:
    """Return `(value, unit, rule)` in the lab's expected unit, or None if not convertible.

    An unknown lab code keeps its unit and is flagged, because we cannot check it.
    """
    expected = EXPECTED_UNITS.get(code)
    if expected is None:
        return value, unit or None, FLAG_UNKNOWN_LAB_CODE
    if code == TOTAL_PROTEIN_LOINC and unit == "g/dL" and value >= TOTAL_PROTEIN_RESCALE_FROM:
        return value / 10.0, expected, FLAG_UNIT_RESCALED
    if unit == expected:
        return value, expected, None
    if unit in EQUIVALENT_UNITS.get(code, ()):
        return value, expected, CHANGE_UNIT_RENAMED
    if code == GLOBULIN_LOINC and unit == "g/L" and value < GLOBULIN_RELABEL_BELOW:
        return value, expected, FLAG_UNIT_RELABELLED
    converter = UNIT_CONVERSIONS.get(code, {}).get(unit)
    if converter is None:
        return None
    return converter(value), expected, CHANGE_UNIT_CONVERTED


def normalize_observation_value(
    code: str,
    raw_value: str,
    raw_units: str,
    raw_type: str,
) -> ObservationResult:
    """Normalize an observation value and unit.

    A blank TYPE is treated as numeric when VALUE is a number. Any other type
    label is stored as text, without a unit. ECG recordings are not stored.
    """
    obs_type = raw_type.strip().lower()
    val_text = raw_value.strip()
    unit_text = raw_units.strip()
    number = _parse_number(val_text)
    rules: list[str] = []

    if not obs_type and number is not None:
        obs_type = "numeric"
        rules.append(FLAG_TYPE_INFERRED)

    if obs_type != "numeric":
        if unit_text:
            rules.append(CHANGE_TEXT_UNIT_DROPPED)
        if val_text and code in WAVEFORM_CODES:
            rules.append(CHANGE_WAVEFORM_DROPPED)
            val_text = ""
        return ObservationResult(None, val_text or None, None, None, tuple(rules))

    if not val_text:
        return _rejected(REASON_MISSING_REQUIRED)
    if number is None:
        return _rejected(REASON_IMPLAUSIBLE_VALUE)

    converted = _to_expected_unit(code, number, unit_text)
    if converted is None:
        return _rejected(REASON_UNKNOWN_UNIT)
    value, unit, unit_rule = converted
    if unit_rule is not None:
        rules.append(unit_rule)

    low, high = PLAUSIBLE_RANGES.get(code, (-math.inf, math.inf))
    if not low <= value <= high:
        return _rejected(REASON_IMPLAUSIBLE_VALUE)
    return ObservationResult(value, None, unit, None, tuple(rules))
