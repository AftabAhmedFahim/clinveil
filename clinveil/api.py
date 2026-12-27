"""FastAPI application for ClinVeil.

Phase 0 stub: exposes only GET /api/health.
"""

from fastapi import FastAPI

app = FastAPI(title="ClinVeil", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
