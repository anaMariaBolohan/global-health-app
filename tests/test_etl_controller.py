"""Presentation controller tests for /actions/extract and /actions/load with FakeEtlService."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies import get_etl_service
from etl.step_result import StepResult


class FakeEtlService:
    """In-memory stub recording calls without downloading files or touching PostgreSQL."""

    def __init__(self, results: list[StepResult]) -> None:
        self._results = results
        self.calls: list[str] = []

    def extract_all(self) -> list[StepResult]:
        self.calls.append("extract")
        return self._results

    def transform_and_load_all(self) -> list[StepResult]:
        self.calls.append("transform_and_load")
        return self._results


def test_post_extract_calls_service_and_renders_results(
    app: FastAPI,
    client: TestClient,
) -> None:
    fake = FakeEtlService(
        [
            StepResult.ok("WHO GHO", "MALARIA_EST_INCIDENCE", "MALARIA_EST_INCIDENCE_from2000.json (12,345 bytes)"),
            StepResult.from_error("WHO GHO", "MALARIA_EST_DEATHS", RuntimeError("<script>boom</script>")),
        ]
    )
    app.dependency_overrides[get_etl_service] = lambda: fake

    resp = client.post("/actions/extract")
    assert resp.status_code == 200
    assert fake.calls == ["extract"]
    assert "Extract complete" in resp.text
    assert "MALARIA_EST_INCIDENCE" in resp.text
    assert "1 ok" in resp.text
    assert "1 failed" in resp.text
    # Autoescaping prevents XSS in upstream error messages
    assert "<script>boom</script>" not in resp.text
    assert "&lt;script&gt;boom&lt;/script&gt;" in resp.text


def test_post_load_calls_service_and_renders_results(
    app: FastAPI,
    client: TestClient,
) -> None:
    fake = FakeEtlService(
        [
            StepResult.ok("World Bank", "countries (SSF)", "loaded=48"),
            StepResult.skipped("WHO GHO", "MALARIA_EST_CASES", "missing file"),
        ]
    )
    app.dependency_overrides[get_etl_service] = lambda: fake

    resp = client.post("/actions/load")
    assert resp.status_code == 200
    assert fake.calls == ["transform_and_load"]
    assert "Transform &amp; Load complete" in resp.text
    assert "loaded=48" in resp.text
    assert "1 skipped" in resp.text


def test_get_on_action_routes_returns_405(client: TestClient) -> None:
    assert client.get("/actions/extract").status_code == 405
    assert client.get("/actions/load").status_code == 405
