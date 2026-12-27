# ClinVeil: Architecture

## Stack
- Python 3.11+, DuckDB, FastAPI, Uvicorn, pytest
- Frontend: React, Vite, TypeScript, Tailwind CSS, Motion (animation), lucide-react (icons). FastAPI serves the built files.
- No external services or network calls at run time

## Flow

```
CSV folder
  -> ingest     (all columns as text, keep source row numbers)
  -> validate   (rejects go to the rejection log)
  -> normalize  (dates, drug names, units, duplicates)
  -> privacy    (pseudonyms, column allowlist, date shift)
  -> clean store (build/clinveil.duckdb)
  -> query layer (counts only, minimum 10)
  -> FastAPI -> React dashboard
```

Raw data is staged in memory only. The file on disk holds clean, de-identified data.

## Commands

```
python -m clinveil run --data <folder> [--out build] [--no-shift]
python -m clinveil answer [--out build]
python -m clinveil break [--out build]     # run the bad input scenarios
python -m clinveil serve [--out build]     # http://127.0.0.1:8000
```

## Layout

```
clinveil/          config.py, reference.py (unit, brand and drug tables), ingest.py,
                   validate.py, normalize.py, privacy.py, store.py, queries.py, report.py, api.py, cli.py, __main__.py
frontend/          React app
scripts/           verify_answer.py
tests/             tests and tests/fixtures/ (small made-up CSVs)
docs/              DESIGN.md (the one-page submission)
README.md  AI_LOG.md  requirements.txt  .gitignore
```

## Input files

| File | Rows in the official set | Used for |
|---|---|---|
| patients.csv | 3,539 | known patients, birth date |
| conditions.csv | 35,874 | diagnoses (SNOMED) |
| medications.csv | 371,210 | drugs (RxNorm), start and stop times |
| observations.csv | 1,480,409 | labs (LOINC), values, units |

Real CSV headers (inspected in Phase 0):
- `patients.csv`: `Id`, `BIRTHDATE`, `DEATHDATE`, `SSN`, `DRIVERS`, `PASSPORT`, `PREFIX`, `FIRST`, `LAST`, `SUFFIX`, `MAIDEN`, `MARITAL`, `RACE`, `ETHNICITY`, `GENDER`, `BIRTHPLACE`, `ADDRESS`, `CITY`, `STATE`, `COUNTY`, `ZIP`, `LAT`, `LON`, `HEALTHCARE_EXPENSES`, `HEALTHCARE_COVERAGE` (`GENDER` maps to `sex` in the clean store; `Id` is mixed case).
- `conditions.csv`: `START`, `STOP`, `PATIENT`, `ENCOUNTER`, `CODE`, `DESCRIPTION`.
- `medications.csv`: `START`, `STOP`, `PATIENT`, `PAYER`, `ENCOUNTER`, `CODE`, `DESCRIPTION`, `BASE_COST`, `PAYER_COVERAGE`, `DISPENSES`, `TOTALCOST`, `REASONCODE`, `REASONDESCRIPTION`.
- `observations.csv`: `DATE`, `PATIENT`, `ENCOUNTER`, `CODE`, `DESCRIPTION`, `VALUE`, `UNITS`, `TYPE` (`DATE` maps to `obs_date`, `UNITS` maps to `unit`, `VALUE` splits into `value_num`/`value_text`, `TYPE` indicates numeric vs text).

`PATIENT` matches `patients.Id`. A missing required column stops the run with a clear message. All unlisted columns are dropped by the allowlist.

## Validation and normalization rules

| Case | Rule | Reason code |
|---|---|---|
| Malformed CSV line (wrong column count or unclosed quote) | Reject that line only. One line is one record. | `malformed_row` |
| Exact repeat of all source columns | Keep one, remove the rest | `duplicate_row` |
| Patient ID repeated with different details | Keep the first, reject the rest | `conflicting_patient` |
| Blank required field (patient, code, start or date) | Reject | `missing_required` |
| Blank optional field (for example STOP) | Keep as NULL, count the row | `blank_to_null` |
| Impossible or unreadable date | Reject (for `START`/`DATE`/`BIRTHDATE`); if `STOP` is bad, keep row with `stop_date = NULL` and flag; if `DEATHDATE` is bad, keep patient with `death_date = NULL` and flag | `invalid_date` / `invalid_stop` / `invalid_death_date` |
| Date before birth or after the run date | Reject (for `START`/`DATE`/`BIRTHDATE`); if `STOP` or `DEATHDATE` is out of range, keep row with that column set to `NULL` and flag | `date_out_of_range` / `invalid_stop` / `invalid_death_date` |
| STOP earlier than START | Keep row, set `stop_date` to NULL, flag in `run_report` (applies to conditions and medications) | `stop_before_start` |
| Patient not in patients.csv | Reject | `unknown_patient` |
| Known lab in a unit that is not expected and cannot be converted | Reject | `unknown_unit` |
| Lab code not in the expected-unit table | Keep the unit and flag | `unknown_lab_code` |
| Globulin in `g/L` with a value under 10 | Keep the number, set the unit to `g/dL` and flag (our inference) | `unit_relabelled` |
| Total protein in `g/dL` with a value of 20 or more | Read as `g/L`, divide by 10, store as `g/dL` and flag (our inference) | `unit_rescaled` |
| Equivalent unit label (eGFR `mL/min`, enzymes `[iU]/L`) | Change the label, keep the number | `unit_renamed` |
| Unit with a conversion (HbA1c `mmol/mol`, globulin `g/L`, total protein `g/L`) | Convert the number | `unit_converted` |
| Blank TYPE with a numeric VALUE | Store as a number and flag | `type_inferred` |
| ECG recording (code `29303009`) | Keep the row, store `value_text` as NULL (each recording is unique, so it could identify a patient) | `waveform_dropped` |
| Impossible lab value (HbA1c outside 2-25%) | Reject | `implausible_value` |
| Record dated after death | Keep and flag in `run_report` | `after_death` |

- **Files:** UTF-8, with or without a byte order mark.
- **Reporting:** `run_report` holds the rows affected per file for every normalization rule, even when it is 0: `date_format`, `blank_to_null`, `drug_name`, `unit_renamed`, `unit_converted`, `unit_relabelled`, `unit_rescaled`, `text_unit_dropped`, `waveform_dropped`. A row gets at most one of the unit rules. Only kept rows are counted.
- **Dates:** output is `YYYY-MM-DD`. For timestamps, use the calendar date as written. Never convert time zones.
- **Drug names:** map each RxNorm code or description to generic ingredient name(s) by removing dose, form and brand text. Combination drugs keep every ingredient, so a metformin combination is still a metformin row. Any description containing `metformin` (including unseen brands or combinations) always produces a `metformin` row in `medication_ingredients`. Metformin brands such as Glucophage map to metformin. A name outside the known list is flagged as `unmapped_drug` and kept under its cleaned name, so nothing is silently missing.
- **Units:** one expected unit per known lab code, with an explicit conversion table. HbA1c is `%`; from mmol/mol: `% = 0.09148 * value + 2.152`. Globulin in `g/L` is divided by 10 only when the value is 10 or more. Normal globulin is about 2-3.5 g/dL (20-35 g/L), so a smaller number suggests a wrong label. Total protein in `g/dL` is divided by 10 when the value is 20 or more, because normal is about 6-8 g/dL (60-80 g/L). Both are our inference, not something the source states. eGFR `mL/min` is equivalent to `mL/min/{1.73_m2}` because LOINC `33914-3` is defined per 1.73 m2. Text results stay as text with no unit.

## Privacy
- **Allowlist, not blocklist.** Only listed columns reach the clean store, so a new unknown column is dropped.
- Patient ID becomes `P_` + HMAC-SHA256(secret, id), truncated. Stable across runs with the same secret.
- Secret: `CLINVEIL_SECRET`, or a random key created once in a git-ignored file.
- Names, addresses, SSN, licence, passport, coordinates and encounter IDs are dropped.
- The rejection log stores file, source row number, reason code and pseudonym only. **It never stores raw row contents.**
- Logs and error messages never print raw values.

## Date shifting
- One offset per patient, from HMAC(secret, id), between -180 and +180 days, never 0.
- The same offset applies to birth, death, condition, medication and observation dates.
- **Age trap:** shifting can move a leap day across a birthday and change the age. So compute `age_at_start` on every medication row from the original dates, before shifting, and use that column.
- Age is in completed years: year difference, minus 1 if (month, day) of the event is before (month, day) of birth. Do **not** use DuckDB `date_diff('year', ...)`, which counts calendar year boundaries.
- Each run computes the research answer before and after shifting and fails if they differ.

## Clean tables
- `patients(pid, birth_date, death_date, sex)`
- `conditions(pid, code, description, start_date, stop_date)`
- `medications(pid, code, generic_name, start_date, stop_date, age_at_start)`
- `medication_ingredients(pid, ingredient, start_date, age_at_start)`
- `observations(pid, code, description, obs_date, value_num, value_text, unit)`
- `rejections(file, row_number, reason, pid)`
- `run_report(rule, file, rows_affected)`

## Research question logic
1. First metformin date per patient = earliest `start_date` of any metformin ingredient row.
2. Keep patients with `age_at_start >= 18` on that first date.
3. Keep patients with condition code `44054006`, any date.
4. Keep patients with LOINC `4548-4`, `value_num > 5.7`, `obs_date > first_date` (a later day, not the same day).
5. Count distinct patients.

`scripts/verify_answer.py` computes the same number straight from the raw CSVs with plain Python or pandas. It must not import `clinveil`. It prints only the count. Explain any difference before trusting either number.

## Query API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Service status, used by the "API online" badge |
| `GET /api/catalog` | Diagnoses, drugs and labs that have at least 10 patients |
| `POST /api/query/count` | Count by `diagnosis_code`, `drug`, `lab {code, op, value}`, combined with AND |
| `GET /api/research-question` | The answer and the date shift check |
| `GET /api/quality` | Rows loaded, rejected and changed per rule |
| `GET /api/bad-inputs` | Results of the bad input scenarios |

- Responses are `{"status": "ok", "count": n}` or `{"status": "refused", "reason": "..."}`.
- Unusable input (`NaN`, `1e999`, broken Unicode, a null byte in the URL) returns 4xx, and errors never repeat the input.
- `GET /api/quality` counts source rows, not patients, so it may show numbers under 10.
- Every patient count below 10, including 0, is refused with the same message and no number.
- One function applies the rule. No endpoint skips it, and none returns patient rows.
- Inputs are validated against strict schemas and passed to SQL as parameters.

### Differencing risk (explain in DESIGN.md, coding not required)
Two allowed counts can be subtracted to learn about fewer than 10 people, for example `HbA1c > 5.7` minus `HbA1c > 5.8`. Possible defences: fixed threshold bands, refusing queries whose matching set differs from an earlier one by under 10 patients, rounding or noise (differential privacy), query limits, and query audit logs. State that ClinVeil's minimum count alone does not prevent this.

## Dashboard screens
1. **Overview:** research answer, date shift check, rows processed
2. **Query:** pick diagnosis, drug or lab filter; show count or refusal
3. **Data quality:** rows affected per file and rule
4. **Safety:** each bad input, expected result, actual result

A switch in the top bar changes between light and dark theme. The choice is saved in the browser only.

Every screen needs loading, empty and error states. No patient-level data anywhere.

## Bad input scenarios
1. HbA1c in an unknown unit
2. Impossible date such as `2026-02-30`
3. Record for an unknown patient
4. Query narrow enough to single out one patient
5. STOP before START

They use made-up fixtures in `tests/fixtures/`, never edited copies of the official data.
