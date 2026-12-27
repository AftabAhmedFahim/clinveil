# ClinVeil

ClinVeil turns raw synthetic patient CSVs into a clean, de-identified DuckDB store and serves a count-only API and React dashboard.

**Research question:** How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?
**Answer on the Coherent Data Set:** **`66`** (verified against the independent script `scripts/verify_answer.py`).

## Requirements

- Windows PowerShell or Linux/macOS shell
- Python 3.11+ (tested on Python 3.12.10)
- Node.js 20+ and npm (tested on Node.js 24.12.0) to build the frontend

## Data Download

Download the **Coherent Data Set** (synthetic clinical records by MITRE, licensed under **CC BY 4.0**) and place its four CSV files in a folder **outside** this repository:

- `patients.csv` (3,539 rows)
- `conditions.csv` (35,874 rows)
- `medications.csv` (371,210 rows)
- `observations.csv` (1,480,409 rows)

Never copy patient CSVs into the repo. ClinVeil accepts any folder with the same column layout via `--data`.

## Setup

**Windows (PowerShell):**

```powershell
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

Rows affected on the official Coherent Data Set (`1,891,032` read = `1,889,783` kept + `0` rejected + `1,249` removed):

| File | Read | Kept | Rejected | Removed | Rules triggered |
|---|---:|---:|---:|---:|---|
| `patients.csv` | 3,539 | 3,539 | 0 | 0 | — |
| `conditions.csv` | 35,874 | 35,874 | 0 | 0 | — |
| `medications.csv` | 371,210 | 371,210 | 0 | 0 | `stop_before_start`: 70 (kept, `stop_date` cleared), `after_death`: 214 (kept, flagged) |
| `observations.csv` | 1,480,409 | 1,479,160 | 0 | 1,249 | `duplicate_row`: 1,249 (exact full-row duplicates), `after_death`: 2,081 (kept, flagged) |

- **Dates:** Output is `YYYY-MM-DD`, using the written calendar date with no timezone conversion. Unreadable or out-of-range `START`, `DATE`, or `BIRTHDATE` rows are rejected. Bad `STOP` (unreadable, future, before birth, or earlier than `START`) or bad `DEATHDATE` keeps the row, clears that column to `NULL`, and flags it in `run_report`.
- **Drugs:** Normalized to generic names and split into `medication_ingredients` (0 unmapped on the official set; 164 `(CODE, DESCRIPTION)` pairs mapped to 131 distinct `generic_name` values). Combination drugs retain every ingredient, and any description containing `metformin` (including unseen brands or parentheses) always emits a `metformin` row. Unmapped drugs are flagged in `run_report` and still get a fallback ingredient row.
- **Units:** One canonical unit per LOINC code (`4548-4` HbA1c → `%` from `mmol/mol` via `0.09148 * value + 2.152`; `10834-0` globulin → `g/dL` from `g/L`; `1742-6`/`1920-8`/`6768-6` → `U/L` from `[iU]/L`; `33914-3` → `mL/min/{1.73_m2}` from `mL/min`). Text observations keep text with `unit = NULL`. HbA1c outside `2–25%` is rejected as `implausible_value`.
- **Other rejections:** `malformed_row`, `missing_required`, `unknown_patient`, `unknown_unit`.

## Privacy and Date Shifting

- **Allowlist:** Only required columns enter the clean store (`patients.GENDER` maps to `sex`, `observations.DATE` to `obs_date`, `observations.UNITS` to `unit`). Names, addresses, SSN, licence, passport, coordinates, encounter IDs, and cost columns are dropped.
- **Pseudonyms:** Patient IDs become `P_` + first 16 hex chars of HMAC-SHA256 using `CLINVEIL_SECRET` or a random key saved once in git-ignored `build\.clinveil_secret`.
- **Rejection log:** Stores `(file, row_number, reason, pid)` only — never raw row values.
- **Date shifting (default on):** Each patient receives a deterministic non-zero HMAC-SHA256 offset in `[-180, +180]` days, applied uniformly across all five clinical tables (`patients`, `conditions`, `medications`, `medication_ingredients`, `observations`). Validation, `age_at_start` (completed years), and the pre/post-shift research-answer check run strictly in DuckDB `:memory:`; if the answer changes, the run aborts without writing to disk. No original dates touch disk when shifting is enabled.
- **Count-only API:** Bound to `127.0.0.1:8000` with read-only DuckDB connections, strict Pydantic schemas, and parameterized SQL. Endpoints: `GET /api/health`, `GET /api/catalog`, `POST /api/query/count`, `GET /api/research-question`, `GET /api/quality`, `GET /api/bad-inputs`. Every patient count passes through `apply_min_count`, refusing `0–9` with the same message and no number.
- **Known limitation:** Minimum-count suppression alone does not prevent differencing attacks (for example, `70 - 66 = 4`). See [docs/DESIGN.md](docs/DESIGN.md).

## Documentation

- [docs/DESIGN.md](docs/DESIGN.md) — one-page design document
- [AI_LOG.md](AI_LOG.md) — record of AI tools used, mistakes, and changes
- [ARCHITECTURE.md](ARCHITECTURE.md) — design specification and data rules
- [PLAN.md](PLAN.md) — hackathon timeline and scope
- [REVIEW.md](REVIEW.md) — review checklist

## Data Credit

Data used during development and verification is the **Coherent Data Set**, created by **MITRE** and licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**. All test CSVs under `tests/fixtures/` are small made-up fixtures created for this project.
