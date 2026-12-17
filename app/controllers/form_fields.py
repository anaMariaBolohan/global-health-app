"""Helpers for parsing optional HTML form query parameters safely."""

from __future__ import annotations

from app.domain import ObservationSort
from app.models import Sex


def blank_to_none(value: str | None) -> str | None:
    """Convert empty or whitespace-only query parameters to ``None``."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def to_int_or_none(value: str | None) -> int | None:
    """Parse an integer query parameter, returning ``None`` for blanks or invalid text."""
    cleaned = blank_to_none(value)
    if cleaned is None:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def to_sex_or_none(value: str | None) -> Sex | None:
    """Parse a Sex enum query parameter, ignoring blank or unknown codes."""
    cleaned = blank_to_none(value)
    if cleaned is None:
        return None
    try:
        return Sex(cleaned.upper())
    except ValueError:
        return None


def to_sort_or_default(value: str | None) -> ObservationSort:
    """Parse an ObservationSort key, falling back to COUNTRY_ASC for blank or unknown input."""
    cleaned = blank_to_none(value)
    if cleaned is None:
        return ObservationSort.COUNTRY_ASC
    try:
        return ObservationSort(cleaned.lower())
    except ValueError:
        return ObservationSort.COUNTRY_ASC
