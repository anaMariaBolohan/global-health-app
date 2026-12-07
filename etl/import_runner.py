"""Shared Transform & Load runner reused by CLI import scripts and EtlService."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from etl.clean import clean_observations
from etl.load import (
    get_or_create_indicator,
    get_or_create_source,
    get_valid_iso3,
    log_import,
    upsert_observations,
)
from etl.step_result import StepResult

logger = logging.getLogger(__name__)

RAW_ROOT = Path("data/raw")
IMPORT_ERRORS = (ValueError, OSError, SQLAlchemyError)


@dataclass(frozen=True)
class SourceSpec:
    """Static metadata for one external data source."""

    name: str
    url: str
    raw_dir: Path


@dataclass(frozen=True)
class IndicatorSpec:
    """Declarative metadata for one indicator loaded from a cached raw file."""

    code: str
    remote_id: str
    name: str
    unit: str
    category: str
    description: str
    raw_filename: str
    log_url: str


TransformFn = Callable[[Path, str], pd.DataFrame]


def import_indicators_with_session(
    session: Session,
    source: SourceSpec,
    indicators: Sequence[IndicatorSpec],
    transform_fn: TransformFn,
    valid_iso3: set[str],
    source_id: int,
) -> list[StepResult]:
    """Run transform -> clean -> upsert -> import_log for each indicator, committing per indicator."""
    results: list[StepResult] = []
    for ind in indicators:
        path = source.raw_dir / ind.raw_filename
        if not path.exists():
            results.append(
                StepResult.skipped(source.name, ind.code, f"missing {path.name}")
            )
            continue

        try:
            raw = transform_fn(path, ind.code)
            cleaned = clean_observations(raw, valid_iso3)
            indicator_id = get_or_create_indicator(
                session,
                ind.code,
                ind.name,
                ind.unit,
                source_id,
                category=ind.category,
                description=ind.description,
            )
            loaded = upsert_observations(session, cleaned, indicator_id)
            log_import(session, source.name, ind.code, ind.log_url, loaded)
            session.commit()
            outliers = int(cleaned["is_outlier"].sum()) if not cleaned.empty else 0
            results.append(
                StepResult.ok(
                    source.name,
                    ind.code,
                    f"raw={len(raw)}, clean={len(cleaned)}, loaded={loaded}, outliers={outliers}",
                )
            )
        except IMPORT_ERRORS as error:
            session.rollback()
            logger.exception("%s %s: import failed", source.name, ind.code)
            results.append(StepResult.from_error(source.name, ind.code, error))

    return results


def import_for_loaded_countries(
    source: SourceSpec,
    indicators: Sequence[IndicatorSpec],
    transform_fn: TransformFn,
) -> list[StepResult]:
    """Import indicators for a source that relies on countries already loaded in PostgreSQL."""
    with SessionLocal() as session:
        valid_iso3 = get_valid_iso3(session)
        if not valid_iso3:
            return [
                StepResult.skipped(
                    source.name,
                    "all",
                    "Country table is empty; run World Bank import first.",
                )
            ]

        source_id = get_or_create_source(session, source.name, source.url)
        session.commit()
        return import_indicators_with_session(
            session,
            source,
            indicators,
            transform_fn,
            valid_iso3,
            source_id,
        )


def report_and_exit_on_failure(results: Sequence[StepResult]) -> None:
    """Print typed StepResult rows to stdout and exit with status 1 if any failed."""
    failed: list[str] = []
    for res in results:
        print(f"{res.source:<18} {res.item:<38} [{res.status.value.upper():<7}] {res.detail}")
        if res.is_failed:
            failed.append(res.item)
    if failed:
        print(f"FAILED items: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)
