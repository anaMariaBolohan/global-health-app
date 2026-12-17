"""Integration tests for ObservationRepository against a temporary PostgreSQL schema."""

from __future__ import annotations

from app.domain import ObservationCriteria, ObservationListItem, ObservationSort, Option
from app.models import Sex
from app.repositories.observation_repository import ObservationRepository

ALL = ObservationCriteria()


def _keys(items: list[ObservationListItem]) -> list[tuple[str, str, int, Sex]]:
    return [(i.country_iso3, i.indicator_code, i.year, i.sex) for i in items]


def test_find_returns_rows_in_stable_order(repository: ObservationRepository) -> None:
    items = repository.find(ALL, limit=100, offset=0)

    # Ordered by country name ASC, year DESC, indicator code ASC, sex ASC
    assert _keys(items) == [
        ("FRA", "NY.GDP.PCAP.CD", 2020, Sex.BOTH),
        ("KEN", "MALARIA_EST_INCIDENCE", 2022, Sex.BOTH),
        ("KEN", "NY.GDP.PCAP.CD", 2022, Sex.BOTH),
        ("KEN", "MALARIA_EST_INCIDENCE", 2021, Sex.BOTH),
        ("NGA", "MALARIA_EST_INCIDENCE", 2022, Sex.BOTH),
        ("NGA", "NY.GDP.PCAP.CD", 2022, Sex.BOTH),
        ("NGA", "MALARIA_EST_INCIDENCE", 2020, Sex.BOTH),
        ("ROU", "NY.GDP.PCAP.CD", 2020, Sex.FEMALE),
        ("ROU", "NY.GDP.PCAP.CD", 2020, Sex.MALE),
    ]


def test_find_limit_and_offset_partition_all_rows_without_duplicates(
    repository: ObservationRepository,
) -> None:
    p1 = repository.find(ALL, limit=4, offset=0)
    p2 = repository.find(ALL, limit=4, offset=4)
    p3 = repository.find(ALL, limit=4, offset=8)

    combined = _keys(p1) + _keys(p2) + _keys(p3)
    assert len(combined) == 9
    assert len(set(combined)) == 9
    assert repository.count(ALL) == 9


def test_find_filters_by_region_and_years(repository: ObservationRepository) -> None:
    criteria = ObservationCriteria(
        region="Sub-Saharan Africa",
        year_from=2021,
        year_to=2022,
    )
    items = repository.find(criteria, limit=100, offset=0)

    assert repository.count(criteria) == 5
    assert all(item.region == "Sub-Saharan Africa" for item in items)
    assert all(2021 <= item.year <= 2022 for item in items)


def test_find_filters_by_country_and_indicator(repository: ObservationRepository) -> None:
    criteria = ObservationCriteria(
        country_iso3="NGA",
        indicator_code="MALARIA_EST_INCIDENCE",
    )
    items = repository.find(criteria, limit=100, offset=0)

    assert len(items) == 2
    assert items[0].year == 2022
    assert items[0].is_outlier is True
    assert items[0].value_low is not None and items[0].value_high is not None


def test_find_filters_by_sex(repository: ObservationRepository) -> None:
    male_items = repository.find(ObservationCriteria(sex=Sex.MALE), limit=100, offset=0)
    assert len(male_items) == 1
    assert male_items[0].country_iso3 == "ROU"
    assert male_items[0].sex is Sex.MALE
    assert repository.count(ObservationCriteria(sex=Sex.MALE)) == 1

    female_items = repository.find(ObservationCriteria(sex=Sex.FEMALE), limit=100, offset=0)
    assert len(female_items) == 1
    assert female_items[0].sex is Sex.FEMALE


def test_lookup_lists(repository: ObservationRepository) -> None:
    assert repository.list_regions() == [
        Option(value="Europe & Central Asia", label="Europe & Central Asia"),
        Option(value="Sub-Saharan Africa", label="Sub-Saharan Africa"),
    ]
    assert [o.value for o in repository.list_countries()] == ["FRA", "KEN", "NGA", "ROU"]
    assert [o.value for o in repository.list_indicators()] == [
        "NY.GDP.PCAP.CD",
        "MALARIA_EST_INCIDENCE",
    ]


def test_find_supports_all_sort_modes(repository: ObservationRepository) -> None:
    by_val_desc = repository.find(
        ObservationCriteria(sort=ObservationSort.VALUE_DESC), limit=100, offset=0
    )
    values_desc = [item.value for item in by_val_desc if item.value is not None]
    assert values_desc == sorted(values_desc, reverse=True)

    by_val_asc = repository.find(
        ObservationCriteria(sort=ObservationSort.VALUE_ASC), limit=100, offset=0
    )
    values_asc = [item.value for item in by_val_asc if item.value is not None]
    assert values_asc == sorted(values_asc)

    by_country_desc = repository.find(
        ObservationCriteria(sort=ObservationSort.COUNTRY_DESC), limit=100, offset=0
    )
    assert by_country_desc[0].country_iso3 == "ROU"

    by_year_asc = repository.find(
        ObservationCriteria(sort=ObservationSort.YEAR_ASC), limit=100, offset=0
    )
    years = [item.year for item in by_year_asc]
    assert years == sorted(years)

    outliers_first = repository.find(
        ObservationCriteria(sort=ObservationSort.OUTLIERS_FIRST), limit=100, offset=0
    )
    assert outliers_first[0].is_outlier is True
