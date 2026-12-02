"""Shared JSON reading and schema validation helpers for ETL transform modules."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def read_json_records(path: Path) -> list[dict[str, Any]]:
    """Read a JSON file expected to hold a top-level list of JSON objects."""
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path}: expected a JSON list of records, got {type(raw).__name__}")
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(
                f"{path}: record at index {idx} is {type(item).__name__}, expected object"
            )
    return raw


def require_keys(
    records: list[dict[str, Any]],
    required: Iterable[str],
    *,
    source_label: str = "JSON records",
) -> None:
    """Ensure every record contains all required keys; raise ValueError with details if not."""
    required_set = set(required)
    for idx, rec in enumerate(records):
        missing = required_set - rec.keys()
        if missing:
            raise ValueError(
                f"{source_label}: record {idx} missing required keys {sorted(missing)}"
            )
