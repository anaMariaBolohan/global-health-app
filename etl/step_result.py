"""Typed outcome objects returned by ETL extraction and import steps."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class StepStatus(StrEnum):
    """Outcome status of a single ETL step."""

    OK = "ok"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class StepResult:
    """Immutable result of one extraction or import step."""

    source: str
    item: str
    status: StepStatus
    detail: str

    @property
    def is_failed(self) -> bool:
        return self.status is StepStatus.FAILED

    @classmethod
    def ok(cls, source: str, item: str, detail: str) -> StepResult:
        return cls(source=source, item=item, status=StepStatus.OK, detail=detail)

    @classmethod
    def skipped(cls, source: str, item: str, detail: str) -> StepResult:
        return cls(source=source, item=item, status=StepStatus.SKIPPED, detail=detail)

    @classmethod
    def from_error(cls, source: str, item: str, error: Exception) -> StepResult:
        return cls(
            source=source,
            item=item,
            status=StepStatus.FAILED,
            detail=f"{type(error).__name__}: {error}",
        )
