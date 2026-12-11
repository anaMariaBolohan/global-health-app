"""FastAPI application factory registering SSR views, JSON REST APIs, and static files."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.controllers import (
    analysis_page_controller,
    classification_page_controller,
    etl_controller,
    observation_controller,
    period_average_page_controller,
)
from app.controllers.api import (
    API_DOCS_URL,
    analysis_api,
    ml_api,
    period_average_api,
    reference_data_api,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    """Build the FastAPI app serving both SSR HTML pages and documented REST APIs."""
    app = FastAPI(
        title="Global Health Data Platform — Malaria in Sub-Saharan Africa",
        openapi_url="/api/openapi.json",
        docs_url=API_DOCS_URL,
        redoc_url=None,
    )
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(observation_controller.router)
    app.include_router(etl_controller.router)
    app.include_router(period_average_page_controller.router)
    app.include_router(analysis_page_controller.router)
    app.include_router(classification_page_controller.router)
    app.include_router(reference_data_api.router)
    app.include_router(period_average_api.router)
    app.include_router(analysis_api.router)
    app.include_router(ml_api.router)
    return app


app = create_app()
