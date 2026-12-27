"""Independent check of the research question, straight from the raw CSVs.

Deliberately uses only the standard library and never imports `clinveil`,
so a bug in the pipeline cannot hide here too. Prints only a count.

Usage: python scripts/verify_answer.py --data <folder>
"""

import argparse
import csv
from collections.abc import Iterator
from datetime import date
from pathlib import Path

DIABETES_SNOMED = "44054006"
HBA1C_LOINC = "4548-4"


def rows(folder: Path, name: str) -> Iterator[dict[str, str]]:
    with open(folder / name, newline="", encoding="utf-8-sig") as handle:
        yield from csv.DictReader(handle)


def day(text: str) -> date:
    """Calendar date as written; any time part is ignored."""
    return date.fromisoformat(text[:10])


def age_on(birth: date, when: date) -> int:
    """Age in completed years."""
    return when.year - birth.year - ((when.month, when.day) < (birth.month, birth.day))


def count_patients(folder: Path) -> int:
    births = {r["Id"]: day(r["BIRTHDATE"]) for r in rows(folder, "patients.csv")}

    first_metformin: dict[str, date] = {}
    for r in rows(folder, "medications.csv"):
        if "metformin" not in r["DESCRIPTION"].lower():
            continue
        patient, start = r["PATIENT"], day(r["START"])
        if patient not in first_metformin or start < first_metformin[patient]:
            first_metformin[patient] = start

    diabetic = {
        r["PATIENT"]
        for r in rows(folder, "conditions.csv")
        if r["CODE"] == DIABETES_SNOMED
    }

    eligible = {
        patient
        for patient, start in first_metformin.items()
        if patient in diabetic
        and patient in births
        and age_on(births[patient], start) >= 18
    }

    matched: set[str] = set()
    for r in rows(folder, "observations.csv"):
        patient = r["PATIENT"]
        if r["CODE"] != HBA1C_LOINC or patient not in eligible:
            continue
        if r["UNITS"] != "%":
            raise SystemExit("HbA1c row with a unit other than %; check by hand.")
        if float(r["VALUE"]) > 5.7 and day(r["DATE"]) > first_metformin[patient]:
            matched.add(patient)

    return len(matched)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    print(count_patients(parser.parse_args().data))


if __name__ == "__main__":
    main()
