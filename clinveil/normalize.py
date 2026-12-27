"""Normalization of dates, age, drug names/ingredients, and lab units."""

import math
import re
from datetime import date
from typing import Callable

from clinveil.config import (
    REASON_IMPLAUSIBLE_VALUE,
    REASON_MISSING_REQUIRED,
    REASON_UNKNOWN_UNIT,
)

# Matches YYYY-MM-DD, optionally followed by a timestamp (no timezone conversion).
_DATE_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?$"
)

# Brand-only medication packs/devices whose descriptions omit generic ingredient names.
_BRAND_INGREDIENT_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("jolivette", ("norethindrone",)),
    ("camila", ("norethindrone",)),
    ("errin", ("norethindrone",)),
    ("natazia", ("estradiol valerate", "dienogest")),
    ("yaz", ("drospirenone", "ethinyl estradiol")),
    ("levora", ("levonorgestrel", "ethinyl estradiol")),
    ("seasonique", ("levonorgestrel", "ethinyl estradiol")),
    ("trinessa", ("norgestimate", "ethinyl estradiol")),
    ("ortho tri-cyclen", ("norgestimate", "ethinyl estradiol")),
    ("norinyl", ("norethindrone", "mestranol")),
    ("estrostep fe", ("norethindrone acetate", "ethinyl estradiol", "ferrous fumarate")),
    ("mirena", ("levonorgestrel",)),
    ("kyleena", ("levonorgestrel",)),
    ("liletta", ("levonorgestrel",)),
    ("nuvaring", ("etonogestrel", "ethinyl estradiol")),
    ("verzenio", ("abemaciclib",)),
    ("pulmozyme", ("dornase alfa",)),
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
    "bromide", "carbonate", "fumarate",
})

# Pairs where stripping the trailing salt word breaks the drug name.
_KEEP_SALT_PAIRS: frozenset[tuple[str, str]] = frozenset({
    ("ferrous", "sulfate"),
})

# Explicit conversion table: LOINC code -> (canonical_unit, {raw_unit: converter}).
UnitConverter = Callable[[float], float]
_IDENTITY: UnitConverter = lambda x: x

UNIT_CONVERSIONS: dict[str, tuple[str, dict[str, UnitConverter]]] = {
    "4548-4": (
        "%",
        {
            "%": _IDENTITY,
            "mmol/mol": lambda x: 0.09148 * x + 2.152,
        },
    ),
    "10834-0": (
        "g/dL",
        {
            "g/dL": _IDENTITY,
            "g/L": lambda x: x / 10.0,
        },
    ),
    "1742-6": ("U/L", {"U/L": _IDENTITY, "[iU]/L": _IDENTITY}),
    "1920-8": ("U/L", {"U/L": _IDENTITY, "[iU]/L": _IDENTITY}),
    "6768-6": ("U/L", {"U/L": _IDENTITY, "[iU]/L": _IDENTITY}),
    "33914-3": (
        "mL/min/{1.73_m2}",
        {
            "mL/min/{1.73_m2}": _IDENTITY,
            "mL/min": _IDENTITY,
        },
    ),
}

# Plausible value ranges applied AFTER conversion to the canonical unit.
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = {
    "4548-4": (2.0, 25.0),  # HbA1c (%)
}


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
    cleaned = " ".join(tokens).replace("vitamin_b12", "vitamin b12").strip(" -")
    return cleaned


def normalize_medication(description: str) -> tuple[str, tuple[str, ...], bool]:
    """Map a medication description to `(generic_name, ingredients, mapped_ok)`.

    Combination drugs retain every ingredient. Any description containing
    'metformin' (including unseen brands or combinations) always includes
    'metformin' in `ingredients`.
    """
    raw = description.strip()
    if not raw:
        return "", (), False

    lower_raw = raw.lower()
    has_metformin = "metformin" in lower_raw

    for brand_key, ingredients in _BRAND_INGREDIENT_MAP:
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
    return " / ".join(ingredients_tuple), ingredients_tuple, True


def normalize_observation_value(
    code: str,
    raw_value: str,
    raw_units: str,
    raw_type: str,
) -> tuple[float | None, str | None, str | None, str | None]:
    """Normalize an observation value and unit.

    Returns `(value_num, value_text, unit, reject_reason)`.
    On success `reject_reason` is None; on rejection the first three are None.
    """
    obs_type = raw_type.strip().lower()
    val_text = raw_value.strip()
    unit_text = raw_units.strip()

    if obs_type == "text":
        return None, (val_text or None), None, None

    if obs_type == "numeric":
        if not val_text:
            return None, None, None, REASON_MISSING_REQUIRED
        try:
            num = float(val_text)
        except ValueError:
            return None, None, None, REASON_IMPLAUSIBLE_VALUE
        if not math.isfinite(num):
            return None, None, None, REASON_IMPLAUSIBLE_VALUE

        if code in UNIT_CONVERSIONS:
            canonical_unit, converters = UNIT_CONVERSIONS[code]
            converter = converters.get(unit_text)
            if converter is None:
                return None, None, None, REASON_UNKNOWN_UNIT
            num = converter(num)
            unit_out: str | None = canonical_unit
        else:
            unit_out = unit_text or None

        bounds = PLAUSIBLE_RANGES.get(code)
        if bounds is not None:
            low, high = bounds
            if num < low or num > high:
                return None, None, None, REASON_IMPLAUSIBLE_VALUE

        return num, None, unit_out, None

    # Fallback for any unexpected type label: treat as text without a unit.
    return None, (val_text or None), None, None
