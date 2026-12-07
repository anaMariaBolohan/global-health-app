"""Unit tests for EtlService using stub extract and import jobs (no DB, no network)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.etl_service import EtlService, ExtractJob, ImportJob
from etl.extract_who import WhoApiError
from etl.step_result import StepResult, StepStatus


def test_extract_all_returns_ok_with_byte_size(tmp_path: Path) -> None:
    sample = tmp_path / "MALARIA_EST_INCIDENCE_from2000.json"
    sample.write_text('[{"NumericValue": 299.0}]', encoding="utf-8")

    service = EtlService(
        extract_jobs=[
            ExtractJob(
                source="WHO GHO",
                item="MALARIA_EST_INCIDENCE",
                download=lambda: (sample, "https://example.test/who"),
            )
        ],
        import_jobs=[],
    )

    results = service.extract_all()
    assert len(results) == 1
    assert results[0].status is StepStatus.OK
    assert "MALARIA_EST_INCIDENCE_from2000.json" in results[0].detail
    assert "bytes" in results[0].detail


def test_extract_all_turns_expected_errors_into_failed_step_and_continues(tmp_path: Path) -> None:
    good = tmp_path / "ok.csv"
    good.write_text("entity,code,year,val\n", encoding="utf-8")

    def _boom() -> tuple[Path, str]:
        raise WhoApiError("503 Service Unavailable")

    service = EtlService(
        extract_jobs=[
            ExtractJob(source="WHO GHO", item="MALARIA_EST_DEATHS", download=_boom),
            ExtractJob(source="OWID", item="itn", download=lambda: (good, "https://example.test/owid")),
        ],
        import_jobs=[],
    )

    results = service.extract_all()
    assert [r.status for r in results] == [StepStatus.FAILED, StepStatus.OK]
    assert "WhoApiError" in results[0].detail


def test_extract_all_does_not_hide_unexpected_bug() -> None:
    def _bug() -> tuple[Path, str]:
        raise ZeroDivisionError("unexpected bug")

    service = EtlService(
        extract_jobs=[ExtractJob(source="WHO GHO", item="bug", download=_bug)],
        import_jobs=[],
    )

    with pytest.raises(ZeroDivisionError):
        service.extract_all()


def test_transform_and_load_all_runs_jobs_in_order_and_handles_expected_error() -> None:
    call_order: list[str] = []

    def _wb() -> list[StepResult]:
        call_order.append("World Bank")
        return [StepResult.ok("World Bank", "countries (SSF)", "loaded=48")]

    def _who() -> list[StepResult]:
        call_order.append("WHO GHO")
        raise ValueError("corrupted raw JSON")

    service = EtlService(
        extract_jobs=[],
        import_jobs=[
            ImportJob(source="World Bank", run=_wb),
            ImportJob(source="WHO GHO", run=_who),
        ],
    )

    results = service.transform_and_load_all()
    assert call_order == ["World Bank", "WHO GHO"]
    assert [r.status for r in results] == [StepStatus.OK, StepStatus.FAILED]
    assert "corrupted raw JSON" in results[1].detail
