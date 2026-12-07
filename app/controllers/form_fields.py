"""Helpers for parsing optional HTML form query parameters safely."""

from __future__ import annotations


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
