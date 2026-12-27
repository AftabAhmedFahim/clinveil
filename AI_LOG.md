# ClinVeil: AI Log

A truthful record of the AI tools used, what they did, what they got wrong, and what was changed or rejected.

## Tools Used

- **Claude:** Planning (`ARCHITECTURE.md`, `PLAN.md`, `REVIEW.md`), phase reviews, the independent checker (`scripts/verify_answer.py`), the pre-submission review and its fixes, the dashboard redesign, the logo and the final fixes.
- **Gemini in Antigravity:** Code implementation, tests, aggregate profiling, the first React dashboard, and documentation.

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

- **What the AI did (Gemini):** Rewrote `README.md`, condensed `docs/DESIGN.md` to one page (463 words), updated `AI_LOG.md`, and ran every README command end-to-end (`npm install`, `npm run build`, `run`, `answer`, `break`, `verify_answer.py`, `pytest -q`, and `serve`).
- **What it got wrong:** This log first gave the length of `docs/DESIGN.md` as 712 words and said Phase 6 changed no code. Both were wrong and were corrected after the pre-submission review.
- **Changed or rejected:** No application code changed, but `requirements.txt` was changed from minimum versions to exact pinned versions. All README commands passed on the existing codebase. Note that `python -m venv .venv` and `pip install -r requirements.txt` were already executed in Phase 0 and were not wiped/recreated.

### Phase 7: Pre-submission review and fixes

- **What the AI did (Claude):** One session reviewed the whole repo without changing it. It repeated the answer with its own SQL (`66`), ran made-up edge cases, and reported 3 blockers, 10 "should fix" items and some minor ones. The author then decided what to fix and set the rules. The globulin cut-off of 10 was suggested by Claude in a separate planning chat; the author approved it and passed it on. A second session made the changes and added `tests/test_review_fixes.py`.
- **What the earlier work got wrong (found by the review):**
  1. Globulin was stored 10 times too small (median 0.27). The pipeline trusted the `g/L` label on 12,773 rows whose values only make sense in `g/dL`.
  2. 27,443 unit changes were made but never reported, although the task asks for rows affected per rule. Date, drug name and blank value changes were not counted either.
  3. `NaN`, `1e999` and broken Unicode in a request, and `GET /%00`, returned HTTP 500. The existing test only sent `"NaN"` as a string.
  4. An unclosed quote swallowed the lines after it, and the row totals still looked balanced.
  5. Files with a byte order mark failed, blank `TYPE` turned an HbA1c into text, unexpected units were accepted for most labs, and an unknown brand counted as mapped.
  6. Smaller items: a repeated patient ID with different details was logged as an exact duplicate, a locked database gave a raw error and left a `.tmp` file, one catalog drug name could not be queried, and the leak test covered only the database.
- **Changed:** All of the above, plus README reasons, the data link and the differencing example (70 to 69 isolates one patient). Globulin's stored median is now 2.7 g/dL and the answer is still `66`.
- **Rejected or left alone:** `scripts/verify_answer.py` was not edited, so it stays independent; its limits are in the README. Sideways scrolling at phone width was left as it is.

### Phase 7 follow-up: total protein and unit reporting

- **What the AI did (Claude):** While fixing globulin, it noticed that total protein (`2885-2`) also had an impossible median (68.6 g/dL) and reported it without changing it. Claude suggested a fix with a cut-off of 20 in the separate planning chat; the author approved it and passed it on. Claude then added `unit_rescaled`, checked the evidence (all 12,773 rows share a panel with a mislabelled globulin row), and compared the median of every other numeric lab with its unit.
- **What it got wrong:**
  1. The pre-submission review found the globulin problem but missed total protein.
  2. The Phase 7 fix reported 14,670 rows as `unit_converted`. Claude, in the separate planning chat, questioned whether their numbers had changed, and the author passed the question on. None had, so the name was misleading.
- **Changed:** Total protein's median went from 68.6 to 7.03 g/dL. The 14,670 rows are now `unit_renamed`, and `unit_converted` is only for changed numbers (0 rows in the official data). The dashboard explains each rule. The answer is still `66`.
- **Rejected or left alone:** Other doubtful labs, such as platelet distribution width, are listed in the README and were not changed.

### Frontend redesign

- **What the AI did (Claude):** Rebuilt the dashboard in the style of Corbel by Code And Chill (MIT), a sales dashboard the author chose, and added a Settings page. Added `motion` and `lucide-react`. No Python, API or test files changed. Checked every screen in headless Chrome in 4 palettes and both themes, with scripts for contrast, page width from 390 to 1920 px, keyboard use, and mocked error, empty and refused states.
- **What it got wrong (found by its own checks and screenshots, then fixed):**
  1. The background kept moving with reduced motion on. The rule copied from Corbel was too weak to apply.
  2. Muted text and the "Passed" badge were below 4.5:1 contrast in some palettes.
  3. The heatmap text said "darker" means more rows, which is false in dark themes.
  4. The first dropdown arrow fix left a visible seam, and the gauge showed a stray dot while drawing.
- **Changed from Corbel:** The gauge shows two decimals (99.93%, not 100%). The heatmap uses a log scale and marks "0" and "not reported" differently. The donut has no gaps, because a gap would hide `patients.csv` (0.19%).
- **Rejected:** Count-up numbers, trends, sparklines, scores, sample data, the external font and all sales features.

### Frontend redesign follow-up

- **What the author asked for:** Only the sage palette, a plain white or black background, no Settings page, no left dock, the theme button in the top bar, and clearer donut colours.
- **What the AI did (Claude):** Removed the other three palettes, the palette picker, the Settings page, the dock and the moving background. An old `/settings` link now opens Overview. Cards became neutral with a visible border. No Python, API or test files changed.
- **What it got wrong:**
  1. In the first redesign, `patients.csv` and `conditions.csv` were two similar greens in the donut. They are now purple and gold.
  2. Its first new purple was too close to the `observations.csv` green for red-green colour blindness in light theme. A colour check caught it and it was made brighter.
  3. The Phase 7 entries above credited the author with ideas that came from Claude in a separate planning chat. The author pointed this out and they were corrected.

### Theme switch and status badges

- **What the author asked for:** A moon and sun switch instead of the theme button, and status badges styled like a terminal line with a cursor bar. Only the "API online" bar blinks.
- **What the AI did (Claude):** Built the switch as one `role="switch"` button and restyled the shared `Badge` component. Removed the shield icons from the "Allowed" and "Refused" badges. The date shift badge now says "Passed", with the rest of its old label as plain text beside it, because the full label was too long for a phone in monospace. No Python, API or test files changed.
- **What it got wrong:** The wider badges first made three rows of the Data quality rules table taller at 390 px. A before-and-after measurement caught it, and the table was made wider inside its scroll area.
- **Checks:** `pytest -q` (`69 passed`) and the answer (`66`). Every screen was checked in headless Chrome in both themes on desktop and at 390 px, with badge text at 4.5:1 contrast or more. `docs/DESIGN.md` does not fit one A4 page at 11 pt; it was left unchanged for the author to decide.
- **Logo:** Claude designed the ClinVeil logo, and the author chose it from three concepts.

### Final test fixes

- **What the final test found:** The store still held 2,144 full ECG recordings (`29303009`). Each one is unique, so it could be matched to a patient in the source file. The MIT licence text for Corbel was also missing.
- **What the AI did (Claude):** Checked the text length of every code and found no other case like it. Added the `waveform_dropped` rule, which keeps the row and stores the recording as `NULL`. Added `THIRD_PARTY_LICENSES.md` and made small corrections to the docs.
- **What it got wrong:** The earlier reviews and leak checks looked for names and IDs, so they missed the recordings.
- **Checks:** The answer is still `66` and the row totals did not change.
