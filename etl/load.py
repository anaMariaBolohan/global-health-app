"""Idempotent PostgreSQL loading helpers (upsert + import_log audit trail)."""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Country, ImportLog, Indicator, Observation, Source


def _to_decimal_or_none(value: Any) -> Decimal | None:
    if value is None or pd.isna(value):
        return None
    fval = float(value)
    if math.isnan(fval) or math.isinf(fval):
        return None
    return Decimal(f"{fval:.4f}")


def get_or_create_source(session: Session, name: str, url: str) -> int:
    """Return existing source_id or insert a new Source row."""
    source = session.scalar(select(Source).where(Source.name == name))
    if source is not None:
        if source.url != url:
            source.url = url
        return source.source_id

    source = Source(name=name, url=url)
    session.add(source)
    session.flush()
    return source.source_id


def get_or_create_indicator(
    session: Session,
    code: str,
    name: str,
    unit: str | None,
    source_id: int,
    *,
    category: str | None = None,
    description: str | None = None,
) -> int:
    """Return existing indicator_id or insert a new Indicator row with metadata."""
    indicator = session.scalar(select(Indicator).where(Indicator.code == code))
    if indicator is not None:
        indicator.name = name
        indicator.unit = unit
        if category is not None:
            indicator.category = category
        if description is not None:
            indicator.description = description
        return indicator.indicator_id

    indicator = Indicator(
        code=code,
        name=name,
        unit=unit,
        category=category,
        description=description,
        source_id=source_id,
    )
    session.add(indicator)
    session.flush()
    return indicator.indicator_id


def upsert_countries(session: Session, countries: pd.DataFrame) -> int:
    """Idempotently upsert country dimension rows on primary key ``iso3``."""
    if countries.empty:
        return 0

    rows = [
        {
            "iso3": str(row.iso3),
            "iso2": None if pd.isna(row.iso2) else str(row.iso2),
            "name": str(row.name),
            "region": None if pd.isna(row.region) else str(row.region),
            "subregion": None if pd.isna(row.subregion) else str(row.subregion),
            "income_group": None if pd.isna(row.income_group) else str(row.income_group),
        }
        for row in countries.itertuples(index=False)
    ]

    stmt = insert(Country).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["iso3"],
        set_={
            "iso2": stmt.excluded.iso2,
            "name": stmt.excluded.name,
            "region": stmt.excluded.region,
            "subregion": stmt.excluded.subregion,
            "income_group": stmt.excluded.income_group,
        },
    )
    session.execute(stmt)
    return len(rows)


def get_valid_iso3(session: Session) -> set[str]:
    """Return all ISO3 country codes currently loaded in the ``country`` table."""
    return set(session.scalars(select(Country.iso3)).all())


def upsert_observations(
    session: Session,
    cleaned: pd.DataFrame,
    indicator_id: int,
    *,
    chunk_size: int = 1000,
) -> int:
    """Idempotently upsert observations using PostgreSQL ON CONFLICT DO UPDATE."""
    if cleaned.empty:
        return 0

    rows = [
        {
            "country_iso3": str(row.country_iso3),
            "indicator_id": indicator_id,
            "year": int(row.year),
            "sex": str(row.sex),
            "value": _to_decimal_or_none(row.value),
            "value_low": _to_decimal_or_none(row.value_low),
            "value_high": _to_decimal_or_none(row.value_high),
            "is_outlier": bool(row.is_outlier),
        }
        for row in cleaned.itertuples(index=False)
    ]

    for start in range(0, len(rows), chunk_size):
        stmt = insert(Observation).values(rows[start : start + chunk_size])
        stmt = stmt.on_conflict_do_update(
            constraint="uq_observation",
            set_={
                "value": stmt.excluded.value,
                "value_low": stmt.excluded.value_low,
                "value_high": stmt.excluded.value_high,
                "is_outlier": stmt.excluded.is_outlier,
                "imported_at": func.now(),
            },
        )
        session.execute(stmt)

    return len(rows)


def log_import(
    session: Session,
    source_name: str,
    indicator_code: str,
    url: str,
    rows_loaded: int,
) -> None:
    """Record an audit entry in ``import_log`` for reproducibility."""
    session.add(
        ImportLog(
            source_name=source_name,
            indicator_code=indicator_code,
            url=url,
            rows_loaded=rows_loaded,
        )
    )
