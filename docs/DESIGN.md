# ClinVeil: One-Page Design Document

> Skeleton created in Phase 0. Fill in after implementation is complete.

## Problem and Research Question

How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

## Architecture

(To be completed: pipeline stages, de-identification, DuckDB store, query API, React dashboard.)

## Data Rules and Validation

(To be completed: date handling, drug ingredient mapping, unit conversion, rejection log.)

## Privacy and Safety

(To be completed: allowlist, HMAC pseudonymization, date shifting and age trap, minimum-count refusal of `< 10`.)

### Differencing Risk

ClinVeil enforces a minimum count of 10 on every individual query response, refusing counts 0–9 with the same message and no number. **ClinVeil does not prevent differencing attacks.** Two allowed queries whose cohorts overlap can be subtracted to learn about fewer than 10 patients.

**Concrete example from this dataset:**
- Query A (`POST /api/query/count` with `diagnosis_code="44054006"`, `drug="metformin"`, `lab={"code":"4548-4","op":">","value":5.7}`): returns **`70`** (allowed, since 70 ≥ 10).
- Query B (`GET /api/research-question`, adding age ≥ 18 at first metformin start and HbA1c strictly after the first metformin date): returns **`66`** (allowed, since 66 ≥ 10).
- Subtracting Query A minus Query B (`70 - 66 = 4`) isolates **4 patients** who match the diagnosis, metformin, and elevated HbA1c filters but failed the age-at-start or post-initiation timing condition.

The same attack works on numeric thresholds (for example, `HbA1c > 5.7` minus `HbA1c > 5.8`).

**How we could defend against it:**
- Restrict lab filters to fixed threshold bands rather than arbitrary cutoffs.
- Track previous queries per session/user and refuse a new query whose matching patient set differs from an earlier result by fewer than 10 patients.
- Apply rounded buckets or calibrated noise (differential privacy) so exact subtraction cannot recover small differences.
- Add query rate limits and audit logging of query patterns (without storing patient rows).

## Bad Input Tests

(To be completed: summary of scenarios and actual pipeline responses.)

## Limits and What Was Left Out

(To be completed.)

## AI Log Summary

See [AI_LOG.md](../AI_LOG.md).
