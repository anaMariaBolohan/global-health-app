"""REST API tests for /api/analysis/* endpoints and Plotly figure payloads."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies import get_analysis_service
from app.domain import (
    CountryTrend,
    GroupComparison,
    GroupStats,
    IndicatorInfo,
    RelationshipResult,
    ScatterPoint,
    SlopeEstimate,
    StatisticalTest,
    TrendsResult,
    YearValue,
)
from app.errors import InvalidQueryError, UnknownIndicatorError


class FakeAnalysisService:
    def __init__(self, outcome: object) -> None:
        self._outcome = outcome

    def _resolve(self) -> object:
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome

    def compare_groups(self, query: object) -> GroupComparison:
        return self._resolve()  # type: ignore[return-value]

    def trends(self, query: object) -> TrendsResult:
        return self._resolve()  # type: ignore[return-value]

    def relationship(self, query: object) -> RelationshipResult:
        return self._resolve()  # type: ignore[return-value]


def test_group_comparison_returns_stats_and_plotly_figure(
    app: FastAPI,
    client: TestClient,
) -> None:
    ind = IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000")
    comp = GroupComparison(
        indicator=ind,
        first_year=2015,
        last_year=2019,
        group_by="subregion",
        groups=(
            GroupStats("West Africa", 3, 330.0, 330.0, ("A", "B", "C"), (310.0, 330.0, 350.0)),
            GroupStats("Southern Africa", 3, 20.0, 20.0, ("D", "E", "F"), (10.0, 20.0, 30.0)),
        ),
        test=StatisticalTest("Mann-Whitney U", 9.0, 0.049),
    )
    app.dependency_overrides[get_analysis_service] = lambda: FakeAnalysisService(comp)

    r = client.get(
        "/api/analysis/group-comparison?indicator=MALARIA_EST_INCIDENCE&group=West+Africa&group=Southern+Africa"
    )
    assert r.status_code == 200
    body = r.json()
    assert body["test"]["name"] == "Mann-Whitney U"
    assert len(body["figure"]["data"]) == 2
    assert body["figure"]["data"][0]["type"] == "box"


def test_trends_endpoint_returns_slopes_and_plotly_figure(
    app: FastAPI,
    client: TestClient,
) -> None:
    ind = IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000")
    pts = (
        YearValue("GHA", "Ghana", 2010, 380.0),
        YearValue("GHA", "Ghana", 2015, 300.0),
        YearValue("GHA", "Ghana", 2020, 220.0),
    )
    res = TrendsResult(
        indicator=ind,
        first_year=2010,
        last_year=2020,
        trends=(CountryTrend("GHA", "Ghana", 3, SlopeEstimate(-16.0, -18.0, -14.0), 32540.0, pts),),
        skipped=("SYC",),
    )
    app.dependency_overrides[get_analysis_service] = lambda: FakeAnalysisService(res)

    r = client.get("/api/analysis/trends?indicator=MALARIA_EST_INCIDENCE&country=GHA&country=SYC")
    assert r.status_code == 200
    body = r.json()
    assert body["trends"][0]["slope"]["value"] == -16.0
    assert body["skipped"] == ["SYC"]
    assert len(body["figure"]["data"]) == 2  # scatter points + OLS line


def test_relationship_endpoint_returns_correlations_and_scatter_figure(
    app: FastAPI,
    client: TestClient,
) -> None:
    res = RelationshipResult(
        x_indicator=IndicatorInfo("SH.XPD.CHEX.GD.ZS", "Health expenditure", "% of GDP"),
        y_indicator=IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000"),
        control_indicator=IndicatorInfo("NY.GDP.PCAP.CD", "GDP per capita", "US$"),
        x_is_log10=False,
        control_is_log10=True,
        first_year=2015,
        last_year=2019,
        n=20,
        pearson_r=-0.42,
        pearson_p=0.03,
        spearman_rho=-0.48,
        spearman_p=0.02,
        slope=SlopeEstimate(-25.0, -45.0, -5.0),
        intercept=350.0,
        controlled_slope=SlopeEstimate(-10.0, -30.0, 10.0),
        points=(
            ScatterPoint("NGA", "Nigeria", "West Africa", 3.5, 290.0),
            ScatterPoint("ZAF", "South Africa", "Southern Africa", 8.2, 2.0),
        ),
    )
    app.dependency_overrides[get_analysis_service] = lambda: FakeAnalysisService(res)

    r = client.get(
        "/api/analysis/relationship?x=SH.XPD.CHEX.GD.ZS&y=MALARIA_EST_INCIDENCE&control=NY.GDP.PCAP.CD"
    )
    assert r.status_code == 200
    body = r.json()
    assert body["pearson_r"] == -0.42
    assert body["controlled_slope"]["value"] == -10.0
    assert "data" in body["figure"] and "layout" in body["figure"]


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (UnknownIndicatorError("unknown indicator 'BAD'"), 404),
        (InvalidQueryError("choose at least two groups"), 422),
    ],
)
def test_analysis_domain_errors_map_to_http_status_codes(
    app: FastAPI,
    client: TestClient,
    error: Exception,
    expected_status: int,
) -> None:
    app.dependency_overrides[get_analysis_service] = lambda: FakeAnalysisService(error)
    r = client.get("/api/analysis/group-comparison?indicator=BAD&group=West+Africa")
    assert r.status_code == expected_status
    assert r.json() == {"detail": str(error)}
