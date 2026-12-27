# ClinVeil: Build Plan

Dumroo Hackathon 2026, Problem 3: Mini Clinical Data Platform.

**Official end:** Mon 28 Dec 2026, 7:00 PM IST = **7:30 PM Dhaka**.
**Our submit target:** 5:30 PM Dhaka. All times below are Dhaka time.

## Research question (exact wording of the task)

> How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

## Judging

| Area | Points |
|---|---|
| Data correctness, ingestion to query results | 25 |
| Privacy and safety, including bad input tests | 25 |
| Code quality | 20 |
| Original thinking | 15 |
| Demo and explanation, including AI log | 15 |

Finalists explain the code, answer a new research question and make a small change on a 15-minute live call.

## Timeline

| Phase | Time | Work | Done when |
|---|---|---|---|
| 0 | Sun 20:00-20:45 | Scaffold, repo, download data, inspect headers | Project runs, data is outside git |
| 1 | Sun 20:45-23:30 | Ingestion, rejection log, normalization | All four files load, every removed row has a reason |
| 2 | Sun 23:30-01:00 | Privacy, research question, independent check | Pipeline answer equals `scripts/verify_answer.py` |
| - | Mon 01:00-07:30 | Sleep | |
| 3 | Mon 07:30-09:30 | Query API, small-count refusal | API tests pass |
| 4 | Mon 09:30-11:30 | Bad inputs, date shifting | Shifted and unshifted answers match |
| 5 | Mon 11:30-14:30 | Frontend dashboard | All screens work on real pipeline output |
| 6 | Mon 14:30-16:00 | README, one-page design, AI log, clean-clone test | A fresh clone runs from the README alone |
| 7 | Mon 16:00-17:30 | Record demo, make repo public, submit | Repo opens while signed out; submitted |

## Checklist

### Required
- [ ] One command runs the pipeline on any folder with the same layout
- [ ] Every rejected or removed row is recorded with a reason
- [ ] One date format, generic drug names, one unit per lab test
- [ ] Repeated rows, blank values and unknown patients handled, with row counts per rule
- [ ] Names, addresses and all ID numbers replaced or dropped
- [ ] Count queries by diagnosis, lab value and drug; counts under 10 refused
- [ ] Written explanation of the multiple-query (differencing) risk
- [ ] At least three bad inputs, with the pipeline's response shown
- [ ] Setup instructions, demo, one-page design, AI log
- [ ] No data and no secrets in git
- [ ] GitHub repo is public before submitting

### Chosen extras
- [ ] Date shifting across all four files
- [ ] Web dashboard

## If time runs short, cut in this order
1. Dashboard polish and charts
2. Extra dashboard screens (keep research answer and query builder)
3. Date shifting

Never cut correctness, privacy, tests or the written documents.

## Not in scope
Login and user accounts, cloud deployment, patient-level views, an LLM inside the product.

## Open items (check on Discord or the submission page)
- How to submit (repo link, upload, video link)
- Demo length and format
- Team size and pre-written code rules
