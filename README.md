# ClinVeil

ClinVeil turns raw synthetic patient CSVs into a clean, de-identified DuckDB store and serves a count-only API and React dashboard.

**Demo video:** [Watch on YouTube](https://youtu.be/6jEvayEfBqY)

**Research question:** How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?
**Answer on the Coherent Data Set:** **`66`** (the independent script `scripts/verify_answer.py` gives the same number).

## Requirements

- Windows PowerShell or Linux/macOS shell
- Python 3.11+ (tested on Python 3.12.10)
- Node.js 20+ and npm (tested on Node.js 24.12.0) to build the frontend

## Data Download

1. [Download the data](https://dumrooai-my.sharepoint.com/:u:/g/personal/azizul_dumroo_ai/IQCNlCU_IShTT6RMLz9yHqSAAeS2A_P9ysTUT9b8mRa91F0?e=d6IsPb) (45 MB zip, the link from the task PDF, no account needed).
2. Unzip it **outside** this repository. You get a `coherent-clinical-data-csv` folder (about 340 MB) with four files:

- `patients.csv` (3,539 rows)
- `conditions.csv` (35,874 rows)
- `medications.csv` (371,210 rows)
- `observations.csv` (1,480,409 rows)

The records are synthetic, from the [Coherent Data Set](https://registry.opendata.aws/synthea-coherent-data/) by MITRE (CC BY 4.0). Never copy patient CSVs into the repo. ClinVeil accepts any folder with the same column layout via `--data`.

## Setup

**Windows (PowerShell):** the first line allows scripts in this window only. Without it, the default Windows policy blocks both `Activate.ps1` and `npm`.

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd frontend; npm install; npm run build; cd ..
```

**Linux / macOS (bash/zsh):**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
```

## Commands

Run the full pipeline (ingests, validates, normalizes, pseudonymizes, date-shifts in memory, verifies the research answer before and after shifting, and writes `build\clinveil.duckdb`):

```powershell
python -m clinveil run --data <folder>
```

Optional flags: `--out <dir>` (default `build`), `--no-shift` (skips date shifting; dates written to disk remain unshifted).

Other commands:

```powershell
python -m clinveil answer                  # print the guarded research question answer
python -m clinveil break                   # run the 5 bad-input scenarios, save build\bad_inputs.json
python -m clinveil serve                   # serve dashboard + API at http://127.0.0.1:8000
python scripts/verify_answer.py --data <folder>  # independent stdlib-only check
pytest -q                                  # run the test suite
```

All CLI commands accept `--out <dir>` (default `build`).

## Validation and Normalization Rules

Rows on the official data set. For every file, read = kept + rejected + removed:

| File | Read | Kept | Rejected | Removed |
|---|---:|---:|---:|---:|
| `patients.csv` | 3,539 | 3,539 | 0 | 0 |
| `conditions.csv` | 35,874 | 35,874 | 0 | 0 |
| `medications.csv` | 371,210 | 371,210 | 0 | 0 |
| `observations.csv` | 1,480,409 | 1,479,160 | 0 | 1,249 |
| **Total** | **1,891,032** | **1,889,783** | **0** | **1,249** |

The same counts are in the `run_report` table, the `run` output and the Data quality screen.

### Rules that rewrite a value (row kept)

| Rule | patients | conditions | medications | observations | Why |
|---|---:|---:|---:|---:|---|
| `date_format`: timestamps become `YYYY-MM-DD`, using the date as written | 0 | 0 | 371,210 | 1,479,160 | Two files hold dates and two hold timestamps. Converting time zones could move an event to another day and change an age or the answer. |
| `blank_to_null`: a blank optional field becomes `NULL` | 2,000 | 22,007 | 11,819 | 51,831 | A blank usually means "still alive", "still ongoing" or "no unit". Guessing a value would invent data. |
| `drug_name`: description becomes generic name(s) | - | - | 371,210 | - | One drug has many strengths, forms and brands. Combinations keep every ingredient, so a metformin combination still counts as metformin. |
| `unit_renamed`: equivalent label, same number | - | - | - | 14,670 | One spelling per unit. 14,640 are eGFR and 30 are liver enzymes (`[iU]/L` and `U/L` both mean international units). |
| `unit_converted`: number converted to the lab's expected unit | - | - | - | 0 | Values in mixed units cannot be compared. The official data has no such rows, but other folders may: HbA1c in `mmol/mol`, globulin in `g/L` from 10 up, or total protein in `g/L` (both divided by 10). |
| `unit_relabelled`: globulin in `g/L` below 10 is read as `g/dL`, and flagged | - | - | - | 12,773 | **Our inference, not a fact from the source.** See below. |
| `unit_rescaled`: total protein in `g/dL` from 20 up is read as `g/L`, divided by 10 and flagged | - | - | - | 12,773 | **Our inference, not a fact from the source.** See below. |
| `text_unit_dropped`: text results have no unit | - | - | - | 56,477 | Placeholders such as `{nominal}` say nothing about a text answer. |
| `waveform_dropped`: ECG recording (`29303009`) stored as `NULL` | - | - | - | 2,144 | Each value is a whole ECG signal or image, 2,372 to 25,620 characters long, and no two are the same. It works like a fingerprint: anyone with the source file could match it to a patient, despite the pseudonym and shifted dates. No count query uses it. No other code holds text like this (the next longest is 62 characters). |

**Globulin (`10834-0`).** Normal globulin is about 2-3.5 g/dL, which is 20-35 g/L. All 12,773 rows labelled `g/L` hold values from 2.0 to 3.5, so we believe the label is wrong and not the number. Below 10 we keep the number and set the unit to `g/dL`. From 10 upwards we trust the label and divide by 10. The median of all 12,783 globulin rows is 2.7 g/dL. Trusting the label would have given 0.27.

**Total protein (`2885-2`).** This is the opposite mistake. Normal total protein is about 6-8 g/dL, which is 60-80 g/L. All 14,584 rows are labelled `g/dL`, but 12,773 hold values from 60 to 80 and the other 1,811 hold values from 6.0 to 8.5, with nothing in between. From 20 upwards we read the value as `g/L` and divide by 10. Lower values are left alone. Rows correctly labelled `g/L` are also divided by 10, as an ordinary `unit_converted` change with no flag. The median goes from 68.6 to 7.03 g/dL.

The two mistakes come from the same blood panels: all 12,773 of these protein rows share a patient and time with a mislabelled globulin row. After the fix, protein (median 7.0) is close to albumin plus globulin (median 7.2), as it should be, since those two make up total protein.

**eGFR (`33914-3`).** We treat `mL/min` and `mL/min/{1.73_m2}` as the same unit for this code only. [Its LOINC definition](https://www.findacode.com/loinc/33914-3--gfr-serpl-creatinine-bsd-frml-mdrd.html) is already "per 1.73 sq M", and the rows labelled `mL/min` are described in the data as "Glomerular filtration rate/1.73 sq M.predicted". So the label is shortened, and the number needs no change.

**Seen but not changed.** We compared the median of every numeric lab with what its unit allows. These look wrong, but we have no safe correction, so they are stored as they came:

| Lab | Rows | Problem |
|---|---:|---|
| Platelet distribution width (`32207-3`) | 9,684 | Median 337 `fL`, while [typical values are about 9-17](https://healthmatters.io/understand-blood-test-results/platelet-distribution-width-pdw). |
| Lymph node counts (`85343-2`, `85344-0`) and hospital and outpatient visits (`46240-8`) | 230 | Most values are fractions (medians 12.4, 1.5 and 5.95), which a count cannot be. |
| Troponin I (`89579-7`) | 1,801 | Every value is 0.0 `pg/mL`. Possible, but it carries no information. |
| Free thyroxine (`3024-7`) | 9 | Median 0.2 `ng/dl` is very low, while thyrotropin is normal. Possible, but doubtful. |

### Rules that flag a row (row kept)

| Rule | Rows | Why |
|---|---:|---|
| `stop_before_start`: `stop_date` cleared | 70 (medications) | The start is still valid, and the research question depends on it. |
| `invalid_stop`, `invalid_death_date`: unreadable or out-of-range date cleared | 0 | One bad optional date should not remove a patient or a prescription. |
| `after_death`: event dated after death | 214 (medications), 2,081 (observations) | We cannot tell which date is wrong, so we mark it and change nothing. |
| `unmapped_drug`: a name we do not recognise, stored under its cleaned name | 0 | A new drug stays visible instead of being guessed or lost. |
| `unknown_lab_code`: numeric lab outside our unit table, unit kept | 0 | We do not know its correct unit, so we cannot check it. |
| `type_inferred`: blank `TYPE` with a numeric `VALUE`, stored as a number | 0 | As text, the result would silently drop out of every lab query. |

### Rules that reject or remove a row

Each row is logged with file, line number and reason. Only `duplicate_row` occurs in the official data (1,249 observations).

| Rule | Why |
|---|---|
| `duplicate_row`: every source column repeats an earlier row (one is kept) | A repeated export line is not a second event. |
| `conflicting_patient`: a patient ID appears again with different details (first is kept) | We cannot tell which is right, so it is reported separately from a true duplicate. |
| `malformed_row`: wrong number of columns or an unclosed quote | Values could be in the wrong columns. Each line is read on its own, so one bad quote costs one row. |
| `missing_required`: no patient, code, date or numeric value | The row cannot be linked or counted. |
| `invalid_date`, `date_out_of_range`: impossible, before birth, or in the future | Age and "after first metformin" would be meaningless. |
| `unknown_patient`: ID not in `patients.csv` | There is no birth date, so no age. |
| `unknown_unit`: known lab in a unit we do not expect and cannot convert | A wrong unit can turn a normal result into an abnormal one. |
| `implausible_value`: not a number, or HbA1c outside 2-25% | Almost certainly an entry error, and HbA1c decides the answer. |

HbA1c in `mmol/mol` is converted with `% = 0.09148 * value + 2.152`. The unit, brand and drug name tables are in `clinveil/reference.py`. They were built from the official data, plus common metformin brands such as Glucophage and Janumet, so a different folder may show more flags.

**File format:** UTF-8, with or without a byte order mark. One line is one record, so a quoted value that spans several lines is rejected.

### Limits of `verify_answer.py`

The script is short and separate on purpose, so a pipeline bug cannot hide in it. It assumes clean input and has no validation rules, so use it on the official data. On messy data it:

- stops with an error on an impossible or blank date, or a blank HbA1c value
- stops when an HbA1c for an eligible patient is not in `%`, including `mmol/mol`
- finds metformin only when the description contains that word, so it misses "Glucophage 500 MG"
- skips the pipeline's plausibility and date range checks, so the two counts can differ

## Privacy and Date Shifting

- **Allowlist:** Only required columns enter the clean store (`patients.GENDER` maps to `sex`, `observations.DATE` to `obs_date`, `observations.UNITS` to `unit`). Names, addresses, SSN, licence, passport, coordinates, encounter IDs, and cost columns are dropped.
- **Pseudonyms:** Patient IDs become `P_` + first 16 hex chars of HMAC-SHA256 using `CLINVEIL_SECRET` or a random key saved once in git-ignored `build\.clinveil_secret`.
- **Rejection log:** Stores `(file, row_number, reason, pid)` only — never raw row values.
- **Date shifting (default on):** Each patient receives a deterministic non-zero HMAC-SHA256 offset in `[-180, +180]` days, applied uniformly across all five clinical tables (`patients`, `conditions`, `medications`, `medication_ingredients`, `observations`). Validation, `age_at_start` (completed years), and the pre/post-shift research-answer check run strictly in DuckDB `:memory:`; if the answer changes, the run aborts without writing to disk. No original dates touch disk when shifting is enabled.
- **Count-only API:** Bound to `127.0.0.1:8000` with read-only DuckDB connections, strict Pydantic schemas, and parameterized SQL. Endpoints: `GET /api/health`, `GET /api/catalog`, `POST /api/query/count`, `GET /api/research-question`, `GET /api/quality`, `GET /api/bad-inputs`. Every patient count passes through `apply_min_count`, refusing `0–9` with the same message and no number.
- **Row counts are not patient counts:** `GET /api/quality` shows how many source rows each rule touched, including numbers under 10. It never says how many patients those rows belong to, so the minimum-count rule does not apply.
- **Known limitation:** Minimum-count suppression alone does not prevent differencing attacks. For example, patients with type 2 diabetes, metformin and HbA1c `> 5.7` number `70`, and with `> 5.8` number `69`, so subtracting isolates one person. See [docs/DESIGN.md](docs/DESIGN.md).

## Documentation

- [docs/DESIGN.md](docs/DESIGN.md) — one-page design document
- [AI_LOG.md](AI_LOG.md) — record of AI tools used, mistakes, and changes
- [ARCHITECTURE.md](ARCHITECTURE.md) — design specification and data rules
- [PLAN.md](PLAN.md) — hackathon timeline and scope
- [REVIEW.md](REVIEW.md) — review checklist

## Design Credit

The dashboard's look, colour tokens and several components are adapted from [Corbel by Code And Chill](https://21st.dev/@codeandchill/components/corbel-sales-dashboard) (MIT, see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)). Each adapted file says so at the top. Its sales features and sample data are not used. The dashboard has four screens (Overview, Query, Data quality, Safety), one sage palette, and a light or dark theme that the browser remembers.

## Data Credit

Data used during development and verification is the **Coherent Data Set**, created by **MITRE** and licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**. All test CSVs under `tests/fixtures/` are small made-up fixtures created for this project.
