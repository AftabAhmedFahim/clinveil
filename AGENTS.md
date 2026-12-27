# ClinVeil: Agent Instructions

ClinVeil turns raw patient CSVs into a clean, de-identified DuckDB store that answers count queries. It is a 24-hour hackathon entry. The author must be able to explain and change every part on a live call.

## Read first
1. `ARCHITECTURE.md`: design and data rules (source of truth)
2. `PLAN.md`: order of work and scope
3. `REVIEW.md`: checks before a task counts as done

## Hard rules
- Never commit data, `*.duckdb`, `build/`, `.env` or key files. Test fixtures made by us are the only CSVs allowed.
- Never print, log or paste raw patient values (names, addresses, IDs), including in errors, tests and chat.
- Use only the official synthetic data and test data created from it. Never real patient data.
- Never put passwords or API keys in the code.
- Never hard-code patient IDs, the research answer or a data path.
- Never return patient-level rows from the API. All counts go through the minimum-count function.
- Do not change a data rule silently. Say so, then update `ARCHITECTURE.md`.

## How to work
- One phase at a time, in the order in `PLAN.md`. Stop after each phase and report.
- Inspect real CSV headers before writing code that uses them.
- Keep it small and readable. No extra frameworks or features that were not asked for.
- Type hints, short functions, one job per module. SQL values go in parameters.
- Add tests with the code, then run them. Report real output, including failures.
- Check library behaviour you are unsure of in its documentation instead of guessing.
- Ask before deleting files, rewriting git history or adding a large dependency.

## Commands
```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m clinveil run --data <folder>
python -m clinveil serve
pytest -q
cd frontend; npm install; npm run build
```

## AI log
After each phase, add an entry to `AI_LOG.md`: what the AI did, what it got wrong, and what was changed or rejected. Record only things that happened. Do not invent mistakes.

## Git
Small commits with clear messages (`feat:`, `fix:`, `test:`, `docs:`). Run `git status` before every commit. Commit or push only when the author asks.
