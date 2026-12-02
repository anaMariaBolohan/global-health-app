"""World Bank Indicators API v2 extractor.

Downloads raw JSON country metadata and indicator series and caches them under
``data/raw/worldbank/``.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://api.worldbank.org/v2"
HTTP_TIMEOUT_S = 60
PER_PAGE = 1000
MAX_RETRIES = 4
RETRY_BACKOFF_S = 2.0
_HEADERS = {"User-Agent": "global-health-app/1.0 (malaria-ssa-research)"}
_DEFAULT_RAW_DIR = Path("data/raw/worldbank")


class WorldBankApiError(RuntimeError):
    """Raised when the World Bank API returns an unexpected response shape."""


def _save_raw(output_dir: Path, filename: str, rows: list[dict[str, Any]]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return path


def _get_with_retry(url: str, params: dict[str, Any]) -> requests.Response:
    """GET a World Bank API page with exponential backoff on transient failures."""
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
                    "World Bank API returned HTTP %d for %s (attempt %d/%d); retrying in %.1fs",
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
                    "World Bank API request error for %s (attempt %d/%d): %s; retrying in %.1fs",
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


def _get_all_pages(
    endpoint: str,
    base_params: dict[str, Any],
) -> tuple[list[dict[str, Any]], str]:
    """Fetch all pages of a World Bank v2 endpoint and verify the [meta, data] shape."""
    url = f"{BASE_URL}/{endpoint.lstrip('/')}"
    page = 1
    records: list[dict[str, Any]] = []
    first_request_url: str | None = None

    while True:
        params = {
            **base_params,
            "format": "json",
            "per_page": PER_PAGE,
            "page": page,
        }
        response = _get_with_retry(url, params=params)
        if first_request_url is None:
            first_request_url = response.url

        body: object = response.json()
        if not (isinstance(body, list) and len(body) == 2):
            raise WorldBankApiError(f"{url}: unexpected response {body!r}")

        meta, data = body
        if not isinstance(meta, dict) or "pages" not in meta:
            raise WorldBankApiError(f"{url}: missing page metadata in {meta!r}")

        if data is not None and not isinstance(data, list):
            raise WorldBankApiError(f"{url}: expected list of records, got {data!r}")

        records.extend(data or [])
        total_pages = int(meta["pages"])
        if total_pages == 0 or page >= total_pages:
            return records, first_request_url or url
        page += 1


def download_worldbank_countries(
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download the complete World Bank country and aggregate catalog."""
    records, url = _get_all_pages("country", {})
    path = _save_raw(output_dir or _DEFAULT_RAW_DIR, "countries.json", records)
    logger.info("Saved %d World Bank country rows -> %s", len(records), path)
    return path, url


def download_worldbank_indicator(
    code: str,
    year_from: int = 2000,
    year_to: int = 2024,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download all-country records for one World Bank indicator across a year range."""
    records, url = _get_all_pages(
        f"country/all/indicator/{code}",
        {"date": f"{year_from}:{year_to}"},
    )
    path = _save_raw(
        output_dir or _DEFAULT_RAW_DIR,
        f"{code}_{year_from}_{year_to}.json",
        records,
    )
    logger.info("Saved %d World Bank rows for %s -> %s", len(records), code, path)
    return path, url


def download_worldbank_indicator_for_year(
    code: str,
    year: int,
    *,
    output_dir: Path | None = None,
) -> tuple[Path, str]:
    """Download all-country records for one World Bank indicator for a single year."""
    records, url = _get_all_pages(
        f"country/all/indicator/{code}",
        {"date": str(year)},
    )
    path = _save_raw(
        output_dir or _DEFAULT_RAW_DIR,
        f"{code}_{year}.json",
        records,
    )
    logger.info("Saved %d World Bank rows for %s (%d) -> %s", len(records), code, year, path)
    return path, url
