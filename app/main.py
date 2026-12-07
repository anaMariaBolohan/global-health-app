"""FastAPI application factory registering the Lab 3 SSR routers."""

from __future__ import annotations

from fastapi import FastAPI

from app.controllers import etl_controller, observation_controller


def create_app() -> FastAPI:
    """Create the server-side rendered FastAPI application.

    No JSON API is exposed in Lab 3, so the automatic OpenAPI schema and docs
    endpoints are disabled until Lab 4.
    """
    app = FastAPI(
        title="Global Health Data Platform — Malaria in Sub-Saharan Africa",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )
    app.include_router(observation_controller.router)
    app.include_router(etl_controller.router)
    return app


app = create_app()
