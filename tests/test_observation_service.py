"""Unit tests for ObservationService using an in-memory FakeRepository (no DB, no HTTP)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain import ObservationCriteria, ObservationListItem, Option
from app.models import Sex
from app.services.observation_service import ObservationService


def _item(year: int, *, sex: Sex = Sex.BOTH) -> ObservationListItem:
    return ObservationListItem(
        country_name="Nigeria",
        country_iso3="NGA",
        region="Sub-Saharan Africa",
        subregion="West Africa",
        indicator_code="MALARIA_EST_INCIDENCE",
        indicator_name="Malaria incidence (estimate)",
        unit="cases per 1,000 population at risk per year",
        year=year,
        sex=sex,
        value=Decimal("299.00"),
    )


class FakeRepository:
    """Holds list items in memory and records all queries received."""

    def __init__(self, total_items: int) -> None:
        self.items = [_item(2000 + index) for index in range(total_items)]
        self.find_calls: list[tuple[ObservationCriteria, int, int]] = []
        self.count_calls: list[ObservationCriteria] = []

    def find(
        self,
        criteria: ObservationCriteria,
        *,
        limit: int,
        offset: int,
    ) -> list[ObservationListItem]:
        self.find_calls.append((criteria, limit, offset))
        return self.items[offset : offset + limit]

    def count(self, criteria: ObservationCriteria) -> int:
        self.count_calls.append(criteria)
        return len(self.items)

    def list_countries(self) -> list[Option]:
        return [Option(value="NGA", label="Nigeria (NGA)")]

    def list_indicators(self) -> list[Option]:
        return [Option(value="MALARIA_EST_INCIDENCE", label="Malaria incidence")]

    def list_regions(self) -> list[Option]:
        return [Option(value="Sub-Saharan Africa", label="Sub-Saharan Africa")]


def _service(total_items: int, page_size: int = 4) -> tuple[ObservationService, FakeRepository]:
    repo = FakeRepository(total_items)
    return ObservationService(repo, page_size=page_size), repo


@pytest.mark.parametrize(
    ("number", "expected_offset", "expected_len", "has_prev", "has_next"),
    [
        (1, 0, 4, False, True),
        (2, 4, 4, True, True),
        (3, 8, 1, True, False),
    ],
)
def test_get_page_asks_repository_for_one_page(
    number: int,
    expected_offset: int,
    expected_len: int,
    has_prev: bool,
    has_next: bool,
) -> None:
    service, repo = _service(total_items=9, page_size=4)
    criteria = ObservationCriteria(country_iso3="NGA")

    page = service.get_page(criteria, number)

    assert repo.find_calls == [(criteria, 4, expected_offset)]
    assert repo.count_calls == [criteria]
    assert len(page.items) == expected_len
    assert page.total_items == 9
    assert page.total_pages == 3
    assert page.has_previous is has_prev
    assert page.has_next is has_next


def test_empty_result_still_reports_page_1_of_1() -> None:
    service, _ = _service(total_items=0, page_size=4)
    page = service.get_page(ObservationCriteria(), 1)
    assert page.items == []
    assert page.total_pages == 1
    assert page.has_previous is False
    assert page.has_next is False


def test_invalid_page_size_raises_value_error() -> None:
    with pytest.raises(ValueError, match="page_size"):
        ObservationService(FakeRepository(0), page_size=0)


def test_invalid_page_number_raises_value_error() -> None:
    service, _ = _service(total_items=5)
    with pytest.raises(ValueError, match="page numbers start at 1"):
        service.get_page(ObservationCriteria(), 0)


def test_get_filter_options_returns_repository_lookups() -> None:
    service, _ = _service(total_items=0)
    options = service.get_filter_options()
    assert options.countries == [Option(value="NGA", label="Nigeria (NGA)")]
    assert options.indicators == [Option(value="MALARIA_EST_INCIDENCE", label="Malaria incidence")]
    assert options.regions == [Option(value="Sub-Saharan Africa", label="Sub-Saharan Africa")]
    assert [opt.value for opt in options.sexes] == ["BTSX", "MLE", "FMLE"]


def test_get_page_forwards_sex_filter_to_repository() -> None:
    service, repo = _service(total_items=3, page_size=4)
    criteria = ObservationCriteria(country_iso3="ROU", sex=Sex.MALE)

    service.get_page(criteria, 1)

    assert repo.find_calls == [(criteria, 4, 0)]
    assert repo.count_calls == [criteria]
