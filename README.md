# ClinVeil

Mini clinical data platform that turns raw patient CSVs into a clean, de-identified DuckDB store and answers count queries with a minimum-count safeguard.

> Status: Phase 0 scaffold. Pipeline logic, privacy controls, query endpoints, and dashboard screens are not implemented yet.

## Requirements

- Python 3.11+
- Node.js 20+ (for the frontend)

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Commands

```powershell
python -m clinveil --help
python -m clinveil run --data <folder>
python -m clinveil answer
python -m clinveil break
python -m clinveil serve
pytest -q
```

## Frontend

```powershell
cd frontend
npm install
npm run build
```

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — design and data rules
- [PLAN.md](PLAN.md) — build plan and scope
- [REVIEW.md](REVIEW.md) — review checklist
- [docs/DESIGN.md](docs/DESIGN.md) — one-page design submission
- [AI_LOG.md](AI_LOG.md) — log of AI-assisted work
