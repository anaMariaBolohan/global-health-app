"""Presentation controller for browser-triggered ETL pipeline actions."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.dependencies import get_etl_service
from app.services.etl_service import EtlService
from etl.step_result import StepResult, StepStatus

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(prefix="/actions", include_in_schema=False)


def _render_step_results(
    request: Request,
    *,
    action: str,
    description: str,
    results: Sequence[StepResult],
) -> HTMLResponse:
    ok_count = sum(1 for r in results if r.status is StepStatus.OK)
    skipped_count = sum(1 for r in results if r.status is StepStatus.SKIPPED)
    failed_count = sum(1 for r in results if r.status is StepStatus.FAILED)
    return templates.TemplateResponse(
        request,
        "action_result.html",
        {
            "action": action,
            "description": description,
            "results": list(results),
            "ok_count": ok_count,
            "skipped_count": skipped_count,
            "failed_count": failed_count,
        },
    )


@router.post("/extract", response_class=HTMLResponse)
def extract(
    request: Request,
    service: Annotated[EtlService, Depends(get_etl_service)],
) -> HTMLResponse:
    """Download fresh raw indicator files from WHO, World Bank, and OWID into data/raw/."""
    return _render_step_results(
        request,
        action="Extract",
        description="Downloaded raw data files from WHO GHO, World Bank, and Our World in Data into data/raw/.",
        results=service.extract_all(),
    )


@router.post("/load", response_class=HTMLResponse)
def transform_and_load(
    request: Request,
    service: Annotated[EtlService, Depends(get_etl_service)],
) -> HTMLResponse:
    """Transform, clean, flag IQR outliers, and upsert cached raw files into PostgreSQL."""
    return _render_step_results(
        request,
        action="Transform & Load",
        description="Transformed, cleaned, and loaded the cached raw files into PostgreSQL.",
        results=service.transform_and_load_all(),
    )
