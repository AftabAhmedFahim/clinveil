# ClinVeil: AI Log

A truthful record of the AI tools used, what they did, what they got wrong, and what was changed or rejected.

## Tools Used

- **Claude:** Planning (`ARCHITECTURE.md`, `PLAN.md`, `REVIEW.md`), phase reviews, and the independent checker (`scripts/verify_answer.py`).
- **Gemini in Antigravity:** Code implementation, tests, aggregate profiling, React dashboard, and documentation.

## Cross-Phase Issues Caught and Changed

1. **Over-strict `STOP` and `DEATHDATE` rejection rules (from planning doc & Phase 1):** `ARCHITECTURE.md` originally specified rejecting rows with `STOP < START`, and Phase 1 also rejected rows with unreadable/future/before-birth `STOP` or bad `DEATHDATE`. Changed in Phases 2 and 4 so valid `START`/`BIRTHDATE` rows are kept with `stop_date` or `death_date` set to `NULL` and flagged in `run_report` (`stop_before_start`, `invalid_stop`, `invalid_death_date`).
2. **Incomplete first privacy leak check (Phase 2):** The first leak-check script collected `ENCOUNTER` from `conditions.csv` only and checked `NAME_EXACT` only on `pid`, `sex`, `file`, `reason`, and `rule`, skipping other text columns and encounter IDs from `medications.csv` and `observations.csv`. Strengthened in Phase 3 to check every `VARCHAR` column in all 7 tables against all 4 CSVs (including 224,646 encounter IDs) plus case-insensitive name token checks (`0` matches).
3. **`.gitignore` hiding bad-input fixtures (Phase 4):** `.gitignore` had `!tests/fixtures/*.csv`, which un-ignored top-level fixtures but hid the nested `tests/fixtures/bad_inputs/*.csv` files. Fixed by adding `!tests/fixtures/**/*.csv` to `.gitignore`.

## Phase-by-Phase Log

### Phase 0: Project scaffold and header inspection

- **What the AI did (Gemini):** Read `AGENTS.md`, `ARCHITECTURE.md`, `PLAN.md`, and `REVIEW.md`. Inspected only line 1 (headers) of the four external CSVs and compared them against `ARCHITECTURE.md`. Created the folder layout, stubs, `.gitignore`, `requirements.txt`, `pyproject.toml`, doc skeletons, React + Vite + TypeScript + Tailwind starter, and smoke tests.
- **What it got wrong:** First `pytest.exe -q` failed with `ModuleNotFoundError: No module named 'clinveil'` because the repo root was not on `sys.path`. Also `httpx` triggered a `StarletteDeprecationWarning` with Starlette 1.11.2 recommending `httpx2`.
- **Changed or rejected:** Added `pyproject.toml` with `[tool.pytest.ini_options] pythonpath = ["."]` so `pytest -q` passes (`2 passed, 1 warning`). Left `httpx` unchanged and noted the warning.

### Phase 1: Ingestion, validation, rejection log, and normalization

- **What the AI did (Gemini):** Recorded the real CSV headers in `ARCHITECTURE.md`. Profiled all four CSVs using aggregates only (no patient values printed). Implemented `config.py`, `privacy.py` (HMAC-SHA256 pseudonyms), `ingest.py` (streaming text reader, BLAKE2b duplicate detection, allowlist), `normalize.py`, `validate.py`, `report.py`, `store.py`, CLI `run`, made-up fixtures under `tests/fixtures/`, and `tests/test_phase1.py`.
- **What it got wrong:**
  1. Assumed DuckDB 2.0.1 `Appender` had a `.close()` method (`AttributeError` in a probe script).
  2. Initial drug salt-stripping turned `ferrous sulfate` into `ferrous` and missed `hydrobromide` on `dextromethorphan hydrobromide`.
  3. An inline PowerShell Python audit one-liner failed once due to PowerShell quote parsing.
- **Changed or rejected:** Benchmarked `executemany` (13.0s / 100k rows) vs `Appender` (0.025s / 100k rows) and used `Appender` with `flush()`. Added `hydrobromide` to `_SALT_SUFFIXES` and guarded `("ferrous", "sulfate")` in `_KEEP_SALT_PAIRS`. Flagged `after_death` in `run_report` rather than adding extra columns to the clean tables.

### Phase 2: `stop_before_start` rule change, research question, and independent check

- **What the AI did (Gemini & Claude):** Gemini confirmed `0` of the `70` `stop_before_start` medication rows were metformin and that the `1` difference in HbA1c `4548-4` (`31,234` raw vs `31,233` clean) was an exact full-row duplicate. Updated `stop_before_start` to keep rows with `stop_date = NULL` and flag in `run_report`, implemented `apply_min_count` and the research-question SQL in `queries.py`, wired `python -m clinveil answer`, and added `tests/test_phase2.py`. Both the pipeline and Claude's untouched `scripts/verify_answer.py` returned `66`.
- **What it got wrong:** The first leak-check script skipped some text columns and encounter IDs from `medications.csv` and `observations.csv` (see item 2 above). The original `stop_before_start` reject rule came from Claude's planning doc (see item 1 above).
- **Changed or rejected:** Updated the rule and kept `scripts/verify_answer.py` unmodified.

### Phase 3: Strengthened leak test and query API

- **What the AI did (Gemini):** Ran the strengthened all-column leak audit across all 7 tables and all 4 CSVs (`0` exact matches, `0` case-insensitive name token matches). Built `get_catalog`, `query_patient_count`, `get_quality_report`, strict Pydantic schemas in `api.py`, wired `python -m clinveil serve` on `127.0.0.1:8000`, added `tests/test_phase3.py`, and tested live server responses (`70` allowed, `< 10` refused, `66` research question).
- **What it got wrong:** Adding `question` and `date_shift_check` to `get_research_question_result` broke the exact-equality assertion in `tests/test_phase2.py` on the first run (`1 failed, 15 passed`).
- **Changed or rejected:** Updated `tests/test_phase2.py` to check `status`, `reason`, absence of `count`, and `date_shift_check.status`; re-ran `pytest -q` (`16 passed`).

### Phase 4: Date shifting, validation fixes, bad-input scenarios, and differencing doc

- **What the AI did (Gemini):** Changed bad `STOP` and bad `DEATHDATE` handling to keep rows with `NULL` and flags (`invalid_stop`, `invalid_death_date`). Guaranteed any description containing `metformin` emits a `metformin` ingredient row and unmapped drugs emit a fallback row. Implemented domain-separated `patient_date_offset` (`-180..+180`, never `0`), moved staging to DuckDB `:memory:` so pre/post-shift comparison runs before exporting shifted dates to disk, wired `--no-shift` and `python -m clinveil break`, added `tests/fixtures/bad_inputs/`, `GET /api/bad-inputs`, `tests/test_phase4.py`, and the `70 - 66 = 4` differencing section in `docs/DESIGN.md`.
- **What it got wrong:**
  1. A DuckDB `DATE + INTEGER` probe failed once due to PowerShell quote parsing.
  2. Switching to `:memory:` caused 9 test failures with DuckDB 2.0.1 `ResourceInUseException` because `.fetchone()` left an open streaming result before `con.appender()`.
  3. `.gitignore` initially lacked `!tests/fixtures/**/*.csv`, hiding the nested bad-input fixtures (see item 3 above).
- **Changed or rejected:** Replaced `.fetchone()` with `.fetchall()` in `queries.py`. Re-ran `pytest -q` (`21 passed`), `--no-shift` (`66`), default shifted run (`66`, check passed), `scripts/verify_answer.py` (`66`), and `break` (`5/5` passed). Did not store raw pre/post counts in `run_report`.

### Phase 5: React dashboard served by FastAPI

- **What the AI did (Gemini):** Updated `load_bad_inputs_report` to return `status: "not_run"` when `build/bad_inputs.json` is absent. Mounted `frontend/dist` and SPA fallback routes in `api.py` (keeping unknown `/api/*` returning `404`). Built Overview, Query (including the `Example` button added right after Phase 5), Data quality, and Safety screens with system fonts only, no CDNs, and no extra libraries. Built the frontend, ran `pytest -q` (`22 passed`), and verified routes, assets, and API responses over HTTP.
- **What it got wrong:** Tried writing `frontend/src/App.tsx` without `Overwrite=true` once before retrying.
- **Changed or rejected:** Verified HTTP responses and built bundles; did not inspect screenshots in a browser during the automated run.

### Phase 6: Final documentation

- **What the AI did (Gemini):** Rewrote `README.md`, condensed `docs/DESIGN.md` to one page (712 words), updated `AI_LOG.md`, and ran every README command end-to-end (`npm install`, `npm run build`, `run`, `answer`, `break`, `verify_answer.py`, `pytest -q`, and `serve`).
- **What it got wrong:** None observed during Phase 6 verification.
- **Changed or rejected:** No code changes were made; all README commands passed on the existing codebase. Note that `python -m venv .venv` and `pip install -r requirements.txt` were already executed in Phase 0 and were not wiped/recreated.
