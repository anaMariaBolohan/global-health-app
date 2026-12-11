"""REST API routes for reference lookup data (regions, subregions, countries, indicators)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.controllers.api.errors import domain_errors_as_http
from app.controllers.api.schemas import (
    CountryResponse,
    IndicatorDetailResponse,
    IndicatorResponse,
)
from app.dependencies import get_observation_service
from app.services.observation_service import ObservationService

router = APIRouter(prefix="/api", tags=["reference data"])
Service = Annotated[ObservationService, Depends(get_observation_service)]


@router.get("/regions")
def list_regions(service: Service) -> list[str]:
    """Return distinct region names available in the database."""
    return service.list_regions()


@router.get("/subregions")
def list_subregions(service: Service) -> list[str]:
    """Return distinct Sub-Saharan African UN geoscheme subregions."""
    return service.list_subregions()


@router.get("/countries")
def list_countries(
    service: Service,
    region: str | None = None,
    subregion: str | None = None,
) -> list[CountryResponse]:
    """Return countries as JSON DTOs, optionally filtered by region or subregion."""
    return [
        CountryResponse.from_domain(country)
        for country in service.list_countries(region=region, subregion=subregion)
    ]


@router.get("/indicators")
def list_indicators(service: Service) -> list[IndicatorResponse]:
    """Return the catalog of available malaria and socioeconomic indicators."""
    return [IndicatorResponse.from_domain(ind) for ind in service.list_indicators()]


@router.get("/indicators/{indicator_code}")
def get_indicator(
    indicator_code: str,
    service: Service,
) -> IndicatorDetailResponse:
    """Return detailed metadata for one indicator code, or HTTP 404 if unknown."""
    with domain_errors_as_http():
        info = service.get_indicator(indicator_code)
    return IndicatorDetailResponse.from_domain(info)
