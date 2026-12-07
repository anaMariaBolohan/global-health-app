"""Service layer orchestrating raw data extraction and Transform & Load jobs."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import requests
from sqlalchemy.exc import SQLAlchemyError

from etl import import_owid, import_who, import_worldbank
from etl.extract_owid import OwidApiError, download_owid_chart
from etl.extract_who import WhoApiError, download_who_indicator
from etl.extract_worldbank import (
    WorldBankApiError,
    download_worldbank_countries,
    download_worldbank_indicator,
)
from etl.step_result import StepResult

logger = logging.getLogger(__name__)

EXTRACT_ERRORS = (
    requests.RequestException,
    WhoApiError,
    WorldBankApiError,
    OwidApiError,
    OSError,
    ValueError,
)

IMPORT_ERRORS = (
    ValueError,
    OSError,
    SQLAlchemyError,
)


@dataclass(frozen=True)
class ExtractJob:
    """One raw file download executed by ``EtlService.extract_all()``."""

    source: str
    item: str
    download: Callable[[], tuple[Path, str]]


@dataclass(frozen=True)
class ImportJob:
    """One source import executed by ``EtlService.transform_and_load_all()``."""

    source: str
    run: Callable[[], list[StepResult]]


def default_extract_jobs() -> tuple[ExtractJob, ...]:
    """Build extract jobs directly from the import scripts' indicator lists."""
    jobs: list[ExtractJob] = [
        ExtractJob(
            source=import_worldbank.SOURCE.name,
            item="countries",
            download=download_worldbank_countries,
        )
    ]
    for ind in import_worldbank.INDICATORS:
        jobs.append(
            ExtractJob(
                source=import_worldbank.SOURCE.name,
                item=ind.code,
                download=partial(download_worldbank_indicator, ind.remote_id, 2000, 2024),
            )
        )
    for ind in import_who.INDICATORS:
        jobs.append(
            ExtractJob(
                source=import_who.SOURCE.name,
                item=ind.code,
                download=partial(download_who_indicator, ind.remote_id, 2000),
            )
        )
    for ind in import_owid.INDICATORS:
        jobs.append(
            ExtractJob(
                source=import_owid.SOURCE.name,
                item=ind.code,
                download=partial(download_owid_chart, ind.remote_id),
            )
        )
    return tuple(jobs)


# World Bank runs first because it populates the country table referenced by WHO and OWID.
DEFAULT_IMPORT_JOBS: tuple[ImportJob, ...] = (
    ImportJob(source=import_worldbank.SOURCE.name, run=import_worldbank.import_all),
    ImportJob(source=import_who.SOURCE.name, run=import_who.import_all),
    ImportJob(source=import_owid.SOURCE.name, run=import_owid.import_all),
)


def _run_extract(job: ExtractJob) -> StepResult:
    try:
        path, _ = job.download()
    except EXTRACT_ERRORS as error:
        logger.exception("%s %s: extract failed", job.source, job.item)
        return StepResult.from_error(job.source, job.item, error)

    size = path.stat().st_size
    return StepResult.ok(job.source, job.item, f"{path.name} ({size:,} bytes)")


def _run_import(job: ImportJob) -> list[StepResult]:
    try:
        return job.run()
    except IMPORT_ERRORS as error:
        logger.exception("%s: import failed", job.source)
        return [StepResult.from_error(job.source, "all", error)]


class EtlService:
    """Runs extraction and Transform & Load jobs, returning typed StepResult outcomes.

    Only expected I/O, API, data, and database errors become ``StepStatus.FAILED``
    results; any other exception propagates as a bug rather than being hidden.
    """

    def __init__(
        self,
        extract_jobs: Sequence[ExtractJob] | None = None,
        import_jobs: Sequence[ImportJob] = DEFAULT_IMPORT_JOBS,
    ) -> None:
        self._extract_jobs = (
            tuple(extract_jobs) if extract_jobs is not None else default_extract_jobs()
        )
        self._import_jobs = tuple(import_jobs)

    def extract_all(self) -> list[StepResult]:
        """Download every source into ``data/raw/``; one StepResult per file."""
        return [_run_extract(job) for job in self._extract_jobs]

    def transform_and_load_all(self) -> list[StepResult]:
        """Transform, clean, and load cached raw files for every source in order."""
        return [
            result
            for job in self._import_jobs
            for result in _run_import(job)
        ]
