"""Page controller serving the client-side rendered /classification shell."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.controllers.templating import PLOTLY_JS, templates
from app.services.classification_service import (
    DEFAULT_FEATURES,
    END_PERIOD,
    START_PERIOD,
    TARGET_INDICATOR,
)

router = APIRouter(include_in_schema=False)


@router.get("/classification", response_class=HTMLResponse)
def show_classification(request: Request) -> HTMLResponse:
    """Serve the /classification HTML shell; algorithms and runs use /api/ml/*."""
    return templates.TemplateResponse(
        request,
        "classification.html",
        {
            "plotly_js_url": PLOTLY_JS,
            "target_indicator": TARGET_INDICATOR,
            "start_period": f"{START_PERIOD[0]}–{START_PERIOD[1]}",
            "end_period": f"{END_PERIOD[0]}–{END_PERIOD[1]}",
            "default_features": ",".join(DEFAULT_FEATURES),
            "default_threshold": 50.0,
        },
    )
