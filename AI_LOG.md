# ClinVeil: AI Log

A truthful record of what the AI did in each phase, what it got wrong, and what was changed or rejected.

## Phase 0: Project scaffold and header inspection

- **What the AI did:** Read `AGENTS.md`, `ARCHITECTURE.md`, `PLAN.md`, and `REVIEW.md`. Inspected only the header row (line 1) of all four CSV files in the external data folder and compared them against `ARCHITECTURE.md`. Created the folder layout and module stubs under `clinveil/`, `scripts/verify_answer.py`, `tests/fixtures/.gitkeep`, `tests/test_smoke.py`, `.gitignore`, `requirements.txt`, `pyproject.toml`, `README.md`, `docs/DESIGN.md`, `AI_LOG.md`, and the React + Vite + TypeScript + Tailwind starter under `frontend/`. Created `.venv`, installed `requirements.txt`, ran `python -m clinveil --help`, ran `pytest -q`, and ran `npm install` + `npm run build` in `frontend/`.
- **What it got wrong:** The first `pytest.exe -q` run failed with `ModuleNotFoundError: No module named 'clinveil'` because the repo root was not on `sys.path` when invoking `pytest` directly. Also `requirements.txt` used `httpx`, which triggered a `StarletteDeprecationWarning` with Starlette 1.11.2 recommending `httpx2`.
- **Changed or rejected:** Added `pyproject.toml` with `[tool.pytest.ini_options] pythonpath = ["."]` so plain `pytest -q` passes (`2 passed, 1 warning in 0.29s`). Left `httpx` unchanged for Phase 0 and noted the deprecation warning for review. Did not initialize git, commit, push, or copy any data files into the repo.
