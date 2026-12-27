# ClinVeil: Design Document

## Problem and Answer

How many patients aged 18+ when starting metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date? On the synthetic Coherent Data Set (MITRE, CC BY 4.0), ClinVeil returns **`66`**.

## Design

```
CSVs -> ingest (text, BLAKE2b dedup) -> validate -> normalize -> privacy (HMAC + shift)
     -> DuckDB (:memory: -> build/clinveil.duckdb) -> FastAPI (127.0.0.1) -> React UI
```

`clinveil/` has one module per job. FastAPI also serves the built React dashboard (Overview, Query, Data quality, Safety), which uses no CDNs. No endpoint is patient-level.

**Correctness:** Every file verifies `read = kept + rejected + removed`: `1,891,032` = `1,889,783` + `0` + `1,249` duplicate observations. Every rule reports the rows it changed. A bad `STOP` or `DEATHDATE` clears that field and keeps the row. Timestamps keep their written calendar date. Combination drugs keep every ingredient. Each known lab has one expected unit; others are renamed, converted or rejected. Two unit labels contradict their numbers, in `12,773` rows each: globulin of 2.0-3.5 `g/L` is read as `g/dL`, and total protein of 60-80 `g/dL` is read as `g/L` and divided by 10. This is our inference, so those rows are flagged. Shifting can move a leap day across a birthday, so age is computed before shifting.

**Privacy:** An allowlist drops names, addresses, SSN, licence, passport, coordinates, encounter IDs, and costs. Patient IDs become `P_` + truncated HMAC-SHA256; rejections store `(file, row_number, reason, pid)` only. Date shifting applies one non-zero HMAC offset (`-180..+180` days) across all five tables in `:memory:`, so no original dates hit disk. The API opens DuckDB read-only, validates input strictly, uses SQL parameters, and sends every patient count through `apply_min_count`, which refuses `0–9` identically with no number. A leak audit against all four CSVs found `0` matches; `python -m clinveil break` passes `5/5` bad-input tests.

## Our Additions

The task did not ask for either check. Both ideas came from AI-assisted planning with Claude.

- **Independent checker:** `scripts/verify_answer.py` answers the question from the raw CSVs, using none of our pipeline code. It also returns **`66`**, so a bug would have to be in both to go unnoticed.
- **Before/after date-shift check:** date shifting was an optional bonus; the check is ours. Every run answers the question before and after shifting, and stops without writing a store if the two differ.

## Limits

Refusing counts under 10 **does not prevent differencing attacks**. Type 2 diabetes + metformin + `HbA1c > 5.7` returns **`70`**; with `> 5.8` it returns **`69`**. Both are allowed, but subtracting them isolates **one patient**. We would respond with fixed threshold bands, refusing a query whose patients differ from an earlier one by under 10, rounding or noise, query limits and audit logs. Our drug and unit tables come from this data set, so other data will show more flags and rejections.

## What Was Left Out

Logins, cloud hosting, patient-level views, an in-app LLM and differencing defences, to keep a 24-hour project small.

## AI Log

Gemini in Antigravity wrote the first version of the code, tests, dashboard and docs. Claude handled planning, reviews, `scripts/verify_answer.py`, the review fixes, the dashboard redesign and the logo. **Got wrong, then changed:** rules that rejected rows with a bad `STOP`/`DEATHDATE`, a first leak check that skipped some text columns, and globulin stored 10 times too small. **Rejected:** "correcting" other odd labs without evidence, and trends or scores the data cannot support. Details: [AI_LOG.md](../AI_LOG.md).
