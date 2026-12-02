"""WHO Global Health Observatory (GHO) OData API extractor.

Downloads raw JSON indicator records and caches them under ``data/raw/who/``.
Extraction is intentionally separated from transformation so raw files can be
re-cleaned without calling the API again.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://ghoapi.azureedge.net/api"
HTTP_TIMEOUT_S = 120
MAX_RETRIES = 4
RETRY_BACKOFF_S = 2.0
_HEADERS = {"User-Agent": "global-health-app/1.0 (malaria-ssa-research)"}
_DEFAULT_RAW_DIR = Path("data/raw/who")


class WhoApiError(RuntimeError):
    """Raised when the WHO GHO OData API returns an unexpected response shape."""


def _save_raw(output_dir: Path, filename: str, rows: list[dict[str, Any]]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return path


def _get_with_retry(
    url: str,
    params: dict[str, str] | None = None,
) -> requests.Response:
    """GET a URL with exponential backoff for transient 429/5xx errors."""
    last_exc: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(
                url,
                params=params,
                headers=_HEADERS,
                timeout=HTTP_TIMEOUT_S,
            )
            if response.status_code in (429, 500, 502, 503, 504) and attempt < MAX_RETRIES:
                wait_s = RETRY_BACKOFF_S * (2 ** (attempt - 1))
                logger.warning(
                    "WHO API returned HTTP %d for %s (attempt %d/%d); retrying in %.1fs",
                    response.status_code,
                    url,
                    attempt,
                    MAX_RETRIES,
                    wait_s,
                )
                time.sleep(wait_s)
                continue
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                wait_s = RETRY_BACKOFF_S * (2 ** (attempt - 1))
                logger.warning(
                    "WHO API request error for %s (attempt %d/%d): %s; retrying in %.1fs",
                    url,
                    attempt,
                    MAX_RETRIES,
                    exc,
                    wait_s,
                )
                time.sleep(wait_s)
            else:
                raise
    assert last_exc is not None
    raise last_exc


def _download_rows(
    code: str,
    odata_filter: str,
) -> tuple[list[dict[str, Any]], str]:
    """Follow OData paging links and validate every page envelope."""
    next_url: str | None = f"{BASE_URL}/{code}"
    params: dict[str, str] | None = {"$filter": odata_filter}
    first_request_url: str | None = None
    rows: list[dict[str, Any]] = []

    while next_url:
        response = _get_with_retry(next_url, params=params)
        if first_request_url is None:
            first_request_url = response.url

        payload: object = response.json()
        if not isinstance(payload, dict):
            raise WhoApiError(f"{next_url}: expected a JSON object, got {payload!r}")

        value = payload.get("value", [])
        if not isinstance(value, list):
            raise WhoApiError(f"{next_url}: 'value' is not a list: {value!r}")

        rows.extend(value)

        next_link = payload.get("@odata.nextLink")
        next_url = next_link if isinstance(next_link, str) and next_link else None
        # @odata.nextLink already carries the $filter query parameters; do not resend.
        params = None

    return rows, first_request_url or f"{BASE_URL}/{code}"


def download_who_indicator(
    code: str,
    year_from: int = 2000,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download country-level WHO GHO rows from ``year_from`` onward."""
    odata_filter = f"SpatialDimType eq 'COUNTRY' and TimeDim ge {year_from}"
    rows, url = _download_rows(code, odata_filter)
    path = _save_raw(
        output_dir or _DEFAULT_RAW_DIR,
        f"{code}_from{year_from}.json",
        rows,
    )
    logger.info("Saved %d WHO rows for %s -> %s", len(rows), code, path)
    return path, url


def download_who_indicator_for_year(
    code: str,
    year: int,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download country-level WHO GHO rows for a single year."""
    odata_filter = f"SpatialDimType eq 'COUNTRY' and TimeDim eq {year}"
    rows, url = _download_rows(code, odata_filter)
    path = _save_raw(
        output_dir or _DEFAULT_RAW_DIR,
        f"{code}_{year}.json",
        rows,
    )
    logger.info("Saved %d WHO rows for %s (%d) -> %s", len(rows), code, year, path)
    return path, url
