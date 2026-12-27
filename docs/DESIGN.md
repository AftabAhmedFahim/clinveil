# ClinVeil: Design Document

## Problem and Answer

How many patients aged 18+ when starting metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date? On the synthetic Coherent Data Set (MITRE, CC BY 4.0), ClinVeil returns **`66`**.

## Design

```
CSVs -> ingest (text, BLAKE2b dedup) -> validate -> normalize -> privacy (HMAC + shift)
     -> DuckDB (:memory: -> build/clinveil.duckdb) -> FastAPI (127.0.0.1) -> React UI
```

One module per job in `clinveil/` (`config`, `ingest`, `validate`, `normalize`, `privacy`, `store`, `queries`, `report`, `api`, `cli`). FastAPI serves the built React + TypeScript + Tailwind dashboard (Overview, Query, Data quality, Safety) with no CDNs or patient-level endpoints.

**Correctness:** Every file verifies `read = kept + rejected + removed`. On the official set: `1,891,032` read = `1,889,783` kept + `0` rejected + `1,249` duplicate observations removed; `70` `stop_before_start` rows cleared `stop_date` and flagged; `214` medication and `2,081` observation `after_death` rows were kept and flagged. Bad `STOP`/`DEATHDATE` values clear that field instead of dropping valid starts. Timestamps keep written calendar dates (no timezone conversion). Combination drugs keep every ingredient, any `metformin` text emits a `metformin` row (`0` unmapped), and multi-unit LOINC codes convert to one unit (`4548-4` → `%`). Because shifting can move a leap day across a birthday, `age_at_start` is computed in completed years from original dates before shifting; runs abort if pre- and post-shift answers differ. Independent stdlib-only checker `scripts/verify_answer.py` also returns **`66`**.

**Privacy:** An allowlist drops names, addresses, SSN, licence, passport, coordinates, encounter IDs, and costs. Patient IDs become `P_` + truncated HMAC-SHA256; rejections store `(file, row_number, reason, pid)` only. Date shifting applies one non-zero HMAC offset (`-180..+180` days) across all five tables in `:memory:`, so no original dates hit disk. FastAPI opens DuckDB read-only, validates strict Pydantic schemas, parameterizes SQL, and routes all counts through `apply_min_count`, refusing `0–9` identically with no number. An all-column leak audit against all four CSVs found `0` matches; `python -m clinveil break` passes `5/5` scenarios on made-up fixtures.

## Limits

Minimum-count suppression **does not prevent differencing attacks**. Here, `44054006` + `metformin` + `HbA1c > 5.7` returns **`70`**, and the research question returns **`66`**. Subtracting them (`70 - 66 = 4`) isolates **4 patients**. Defences: fixed threshold bands, blocking overlapping queries whose set differs by under 10, rounding/differential privacy noise, rate limits, and audit logs. Drug/unit maps reflect the Coherent Data Set profile.

## What Was Left Out

Login/accounts, cloud hosting, patient-level views, an in-app LLM, and differencing defences were omitted to keep this 24-hour local prototype small, auditable, and strictly count-only.

## AI Log

Claude handled planning, review, and `scripts/verify_answer.py`; Gemini in Antigravity wrote code, tests, UI, and docs. Fixed mistakes: rules wrongly rejecting bad `STOP`/`DEATHDATE` rows, an initial leak check skipping some text columns, and `.gitignore` hiding `tests/fixtures/bad_inputs/*.csv`. Details: [AI_LOG.md](../AI_LOG.md).
