# ClinVeil: Review Checklist

Use after each phase and once before submission. Report findings as **Blocker**, **Should fix** or **Minor**, with file and line.

## 1. Data correctness (25)
- [ ] Age is taken at the first metformin date, in completed years
- [ ] 18th birthday counts as 18; the day before does not
- [ ] First metformin date is the earliest START of any metformin row, combinations included
- [ ] HbA1c is strictly above 5.7; exactly 5.7 does not count
- [ ] HbA1c on the same day as first metformin does not count
- [ ] Diagnosis `44054006` counts from any date
- [ ] Timestamps keep the written calendar date, with no time zone conversion
- [ ] Patients are counted once (distinct)
- [ ] Rows in = rows kept + rows rejected or removed, for every file
- [ ] `scripts/verify_answer.py` matches the pipeline

## 2. Privacy and safety (25)
- [ ] No names, addresses, original IDs or encounter IDs in the store, API, logs, reports or UI
- [ ] A test searches all outputs for values taken from the raw patient file
- [ ] Rejection log has no raw row contents
- [ ] Counts 0-9 are refused with no number; 10 is allowed
- [ ] Catalog hides items with fewer than 10 patients
- [ ] Malformed or injected query input is rejected safely
- [ ] At least three bad inputs are shown with their responses
- [ ] Differencing risk is explained honestly

## 3. Date shifting
- [ ] Same offset for one patient across all four files
- [ ] Research answer is identical with and without shifting
- [ ] Leap day and birthday boundary tests pass
- [ ] Original dates are not stored

## 4. Code quality (20)
- [ ] Runs on a different data folder with different patients
- [ ] No hard-coded IDs, answers or paths
- [ ] No dead code or unused dependencies
- [ ] `pytest -q` passes
- [ ] The author can explain each module in plain words

## 5. Frontend
- [ ] Loading, empty, refused and error states work
- [ ] Usable on a small laptop screen
- [ ] Shows only real pipeline output, no mock numbers

## 6. Submission (15 + 15)
- [ ] Fresh clone works by following the README only, on Windows
- [ ] `git ls-files` shows no data, database or key
- [ ] `docs/DESIGN.md` fits one page: design, limits, what was left out and why, AI log
- [ ] Origin of any own idea is explained
- [ ] Demo answers the research question and shows the bad input tests
