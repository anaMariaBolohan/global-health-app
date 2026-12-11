"""Shared Jinja2 template engine and pinned client library URLs for page controllers."""

from __future__ import annotations

from pathlib import Path

from fastapi.templating import Jinja2Templates
from plotly.offline import get_plotlyjs_version

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

PLOTLY_JS = f"https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js"
