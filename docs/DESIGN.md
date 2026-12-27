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

(To be completed: explain why minimum-count alone does not stop differencing attacks and list possible defences.)

## Bad Input Tests

(To be completed: summary of scenarios and actual pipeline responses.)

## Limits and What Was Left Out

(To be completed.)

## AI Log Summary

See [AI_LOG.md](../AI_LOG.md).
