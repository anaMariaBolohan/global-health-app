"""Page controller serving the client-side rendered /analysis shell."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.controllers.api import API_DOCS_URL
from app.controllers.templating import PLOTLY_JS, templates
from app.services.analysis_service import (
    DEFAULT_FIRST_YEAR,
    DEFAULT_LAST_YEAR,
    DEFAULT_TREND_FIRST_YEAR,
    DEFAULT_TREND_LAST_YEAR,
)

router = APIRouter(include_in_schema=False)

INCOME_GROUPS = (
    "Low income",
    "Lower middle income",
    "Upper middle income",
    "High income",
)

DEFAULT_TREND_COUNTRIES = ("NGA", "GHA", "KEN", "COD", "UGA")


@router.get("/analysis", response_class=HTMLResponse)
def show_analysis(request: Request) -> HTMLResponse:
    """Serve the /analysis HTML shell; all data and Plotly figures come from /api/analysis/*."""
    return templates.TemplateResponse(
        request,
        "analysis.html",
        {
            "plotly_js_url": PLOTLY_JS,
            "api_docs_url": API_DOCS_URL,
            "first_year": DEFAULT_FIRST_YEAR,
            "last_year": DEFAULT_LAST_YEAR,
            "trend_first_year": DEFAULT_TREND_FIRST_YEAR,
            "trend_last_year": DEFAULT_TREND_LAST_YEAR,
            "income_groups": INCOME_GROUPS,
            "default_indicator": "MALARIA_EST_INCIDENCE",
            "default_x_indicator": "SH.XPD.CHEX.GD.ZS",
            "default_y_indicator": "MALARIA_EST_INCIDENCE",
            "default_control_indicator": "NY.GDP.PCAP.CD",
            "default_trend_countries": ",".join(DEFAULT_TREND_COUNTRIES),
        },
    )
