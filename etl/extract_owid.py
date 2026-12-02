"""Our World in Data (OWID) Grapher CSV extractor.

Downloads curated chart CSV files via ``requests`` (so HTTP status codes and
timeouts are enforced consistently with the other extractors) and caches them
under ``data/raw/owid/``.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

GRAPHER_BASE_URL = "https://ourworldindata.org/grapher"
HTTP_TIMEOUT_S = 60
_HEADERS = {"User-Agent": "global-health-app/1.0 (malaria-ssa-research)"}
_DEFAULT_RAW_DIR = Path("data/raw/owid")


class OwidApiError(RuntimeError):
    """Raised when an Our World in Data CSV download cannot be parsed."""


def _chart_url(slug: str) -> str:
    return (
        f"{GRAPHER_BASE_URL}/{slug}.csv"
        "?v=1&csvType=full&useColumnShortNames=true"
    )


def _download_csv(slug: str) -> tuple[pd.DataFrame, str]:
    url = _chart_url(slug)
    response = requests.get(url, headers=_HEADERS, timeout=HTTP_TIMEOUT_S)
    response.raise_for_status()
    if not response.text.strip():
        raise OwidApiError(f"{url}: received empty CSV response")
    try:
        chart = pd.read_csv(io.StringIO(response.text))
    except Exception as exc:
        raise OwidApiError(f"{url}: failed to parse CSV ({exc})") from exc
    return chart, url


def download_owid_chart(
    slug: str,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download a full OWID Grapher CSV chart and cache it locally."""
    chart, url = _download_csv(slug)
    target_dir = output_dir or _DEFAULT_RAW_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{slug}.csv"
    chart.to_csv(path, index=False)
    logger.info("Saved %d OWID rows for %s -> %s", len(chart), slug, path)
    return path, url


def download_owid_chart_for_year(
    slug: str,
    year: int,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download an OWID chart and save only rows matching ``year``."""
    chart, url = _download_csv(slug)
    year_col = next((c for c in chart.columns if c.lower() == "year"), None)
    if year_col is None:
        raise OwidApiError(f"{url}: missing 'year' column in {list(chart.columns)}")
    filtered = chart[pd.to_numeric(chart[year_col], errors="coerce") == year]
    target_dir = output_dir or _DEFAULT_RAW_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{slug}_{year}.csv"
    filtered.to_csv(path, index=False)
    logger.info("Saved %d OWID rows for %s (%d) -> %s", len(filtered), slug, year, path)
    return path, url
