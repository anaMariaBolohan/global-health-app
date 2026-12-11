"""REST API route for per-period indicator averages across selected countries."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.controllers.api.errors import domain_errors_as_http
from app.controllers.api.schemas import PeriodAveragesResponse
from app.dependencies import get_period_average_service
from app.domain import PeriodAverageQuery
from app.models import Sex
from app.services.period_average_service import (
    AVERAGED_SEX,
    DEFAULT_FIRST_YEAR,
    DEFAULT_LAST_YEAR,
    DEFAULT_PERIOD_YEARS,
    PeriodAverageService,
)

router = APIRouter(prefix="/api", tags=["period averages"])


def period_average_query(
    indicator_code: str,
    country: Annotated[
        list[str] | None,
        Query(description="ISO3 country code; repeat for multiple countries"),
    ] = None,
    first_year: int = DEFAULT_FIRST_YEAR,
    last_year: int = DEFAULT_LAST_YEAR,
    period_years: Annotated[int, Query(ge=1)] = DEFAULT_PERIOD_YEARS,
    sex: Sex = AVERAGED_SEX,
) -> PeriodAverageQuery:
    """Parse query parameters into an immutable PeriodAverageQuery domain object."""
    unique_countries = tuple(
        dict.fromkeys(code.strip().upper() for code in (country or ()) if code.strip())
    )
    return PeriodAverageQuery(
        indicator_code=indicator_code,
        country_iso3s=unique_countries,
        first_year=first_year,
        last_year=last_year,
        period_years=period_years,
        sex=sex,
    )


@router.get("/indicators/{indicator_code}/period-averages")
def get_period_averages(
    query: Annotated[PeriodAverageQuery, Depends(period_average_query)],
    service: Annotated[PeriodAverageService, Depends(get_period_average_service)],
) -> PeriodAveragesResponse:
    """Return period-averaged indicator series as JSON DTOs (numbers, never strings)."""
    with domain_errors_as_http():
        report = service.get_report(query)
    return PeriodAveragesResponse.from_domain(report)
