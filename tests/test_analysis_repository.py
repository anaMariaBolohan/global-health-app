"""PostgreSQL tests for AnalysisRepository.country_means() and yearly_values()."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.repositories.analysis_repository import AnalysisRepository


def test_country_means_aggregates_per_country_with_subregion(
    seeded_session: Session,
) -> None:
    repo = AnalysisRepository(seeded_session)
    rows = repo.country_means(
        ["MALARIA_EST_INCIDENCE"], 2020, 2022, group_by="subregion"
    )

    by_iso = {r.country_iso3: r for r in rows}
    assert set(by_iso) == {"KEN", "NGA"}
    assert by_iso["KEN"].group == "East Africa"
    assert by_iso["KEN"].value == pytest.approx((68.20 + 65.40) / 2, rel=1e-4)
    assert by_iso["NGA"].group == "West Africa"
    assert by_iso["NGA"].value == pytest.approx((304.37 + 299.00) / 2, rel=1e-4)


def test_yearly_values_returns_sorted_years_for_selected_countries(
    seeded_session: Session,
) -> None:
    repo = AnalysisRepository(seeded_session)
    rows = repo.yearly_values("MALARIA_EST_INCIDENCE", ["NGA", "KEN"], 2020, 2022)

    assert [(r.country_iso3, r.year) for r in rows] == [
        ("KEN", 2021),
        ("KEN", 2022),
        ("NGA", 2020),
        ("NGA", 2022),
    ]
