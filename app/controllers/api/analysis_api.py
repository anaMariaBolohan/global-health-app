"""REST API endpoints for Lab 5 statistical analyses (group comparison, trends, relationship)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.controllers.api import figures
from app.controllers.api.errors import domain_errors_as_http
from app.controllers.api.schemas import (
    GroupComparisonResponse,
    RelationshipResponse,
    TrendsResponse,
)
from app.dependencies import get_analysis_service
from app.domain import GroupComparisonQuery, RelationshipQuery, TrendsQuery
from app.services.analysis_service import (
    DEFAULT_FIRST_YEAR,
    DEFAULT_LAST_YEAR,
    DEFAULT_TREND_FIRST_YEAR,
    DEFAULT_TREND_LAST_YEAR,
    AnalysisService,
)

router = APIRouter(prefix="/api/analysis", tags=["analysis"])
Service = Annotated[AnalysisService, Depends(get_analysis_service)]


def _unique(values: list[str] | None, *, upper: bool = False) -> tuple[str, ...]:
    cleaned = [
        (v.strip().upper() if upper else v.strip())
        for v in (values or ())
        if v and v.strip()
    ]
    return tuple(dict.fromkeys(cleaned))


@router.get("/group-comparison")
def get_group_comparison(
    service: Service,
    indicator: str,
    group: Annotated[list[str] | None, Query(description="Group name (repeat >= 2)")] = None,
    group_by: str = "subregion",
    first_year: int = DEFAULT_FIRST_YEAR,
    last_year: int = DEFAULT_LAST_YEAR,
) -> GroupComparisonResponse:
    """Compare country means across 2+ subregions or income groups with a rank-based test."""
    query = GroupComparisonQuery(
        indicator_code=indicator,
        groups=_unique(group),
        first_year=first_year,
        last_year=last_year,
        group_by=group_by,
    )
    with domain_errors_as_http():
        comparison = service.compare_groups(query)
    return GroupComparisonResponse.from_domain(comparison, figures.box_plot(comparison))


@router.get("/trends")
def get_trends(
    service: Service,
    indicator: str,
    country: Annotated[list[str] | None, Query(description="ISO3 country code")] = None,
    first_year: int = DEFAULT_TREND_FIRST_YEAR,
    last_year: int = DEFAULT_TREND_LAST_YEAR,
) -> TrendsResponse:
    """Fit per-country OLS linear trends (value ~ year) with 95% confidence intervals."""
    query = TrendsQuery(
        indicator_code=indicator,
        country_iso3s=_unique(country, upper=True),
        first_year=first_year,
        last_year=last_year,
    )
    with domain_errors_as_http():
        result = service.trends(query)
    return TrendsResponse.from_domain(result, figures.trend_lines(result))


@router.get("/relationship")
def get_relationship(
    service: Service,
    x: str,
    y: str,
    control: str | None = None,
    first_year: int = DEFAULT_FIRST_YEAR,
    last_year: int = DEFAULT_LAST_YEAR,
) -> RelationshipResponse:
    """Compute Pearson r, Spearman rho, OLS slope, and optional confounder-controlled slope."""
    control_clean = control.strip() if control and control.strip() else None
    query = RelationshipQuery(
        x_code=x,
        y_code=y,
        first_year=first_year,
        last_year=last_year,
        control_code=control_clean,
    )
    with domain_errors_as_http():
        result = service.relationship(query)
    return RelationshipResponse.from_domain(result, figures.scatter_with_line(result))
