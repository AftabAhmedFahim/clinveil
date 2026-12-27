"""FastAPI application for ClinVeil.

All patient counts pass through `queries.apply_min_count`, inputs are validated
with strict Pydantic schemas, and DuckDB is opened read-only.
"""

import math
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from clinveil.config import DEFAULT_OUT_DIR
from clinveil.queries import (
    get_catalog,
    get_quality_report,
    get_research_question_result,
    query_patient_count,
)
from clinveil.report import load_bad_inputs_report

DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class LabFilter(BaseModel):
    """Strict schema for a numeric lab filter."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    op: Literal[">", ">=", "<", "<=", "="]
    value: float

    @field_validator("value")
    @classmethod
    def check_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Lab value must be a finite number.")
        return v


class CountQueryRequest(BaseModel):
    """Strict schema for `POST /api/query/count`."""

    model_config = ConfigDict(extra="forbid")

    diagnosis_code: str | None = Field(
        default=None, min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$"
    )
    drug: str | None = Field(
        default=None, min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9 \-]*$"
    )
    lab: LabFilter | None = None

    @field_validator("drug", mode="before")
    @classmethod
    def normalize_drug(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v


def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return 422 without echoing the input.

    FastAPI's default handler repeats the bad value, and values such as NaN or
    broken Unicode cannot be written back as JSON, which turned a 422 into a 500.
    """
    detail = [{"type": error["type"], "msg": error["msg"]} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


def _find_static_file(dist_root: Path, relative_path: str) -> Path | None:
    """Return a file inside the built frontend, or None. Unusable paths raise 404."""
    try:
        candidate = (dist_root / relative_path).resolve()
        is_file = candidate.is_file()
    except (OSError, ValueError) as exc:  # for example a null byte in the URL
        raise HTTPException(status_code=404, detail="Not found") from exc
    return candidate if is_file and dist_root in candidate.parents else None


def create_app(out_dir: Path | None = None, frontend_dist: Path | None = None) -> FastAPI:
    """Build the FastAPI app pointing at the given clean-store directory."""
    store_dir = out_dir or DEFAULT_OUT_DIR
    dist_dir = frontend_dist or DEFAULT_FRONTEND_DIST
    application = FastAPI(title="ClinVeil", version="0.5.0")
    application.add_exception_handler(RequestValidationError, _validation_error)

    @application.get("/api/health")
    def health() -> dict[str, str]:
        """Return service health status."""
        return {"status": "ok"}

    @application.get("/api/catalog")
    def catalog() -> dict[str, list[dict[str, Any]]]:
        """List diagnoses, drugs, and numeric labs with at least 10 patients."""
        try:
            return get_catalog(store_dir)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @application.post("/api/query/count")
    def count_query(payload: CountQueryRequest) -> dict[str, Any]:
        """Return a minimum-count-guarded patient count for AND-combined filters."""
        try:
            return query_patient_count(
                out_dir=store_dir,
                diagnosis_code=payload.diagnosis_code,
                drug=payload.drug,
                lab_code=payload.lab.code if payload.lab else None,
                lab_op=payload.lab.op if payload.lab else None,
                lab_value=payload.lab.value if payload.lab else None,
            )
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @application.get("/api/research-question")
    def research_question() -> dict[str, Any]:
        """Return the guarded research question answer and date-shift check status."""
        try:
            return get_research_question_result(store_dir)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @application.get("/api/quality")
    def quality() -> dict[str, Any]:
        """Return pipeline row counts and rule flags per file."""
        try:
            return get_quality_report(store_dir)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @application.get("/api/bad-inputs")
    def bad_inputs() -> dict[str, Any]:
        """Return results of the five bad-input safety scenarios."""
        return load_bad_inputs_report(store_dir)

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    index_file = dist_dir / "index.html"
    if index_file.is_file():
        dist_root = dist_dir.resolve()

        @application.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(index_file)

        @application.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            return FileResponse(_find_static_file(dist_root, full_path) or index_file)

    return application


app = create_app()
