"""Business rules for browsing, filtering, and paginating health observations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from app.domain import (
    CountryInfo,
    FilterOptions,
    IndicatorInfo,
    ObservationCriteria,
    ObservationListItem,
    ObservationSort,
    Option,
)
from app.errors import UnknownIndicatorError
from app.models import Sex

DEFAULT_PAGE_SIZE = 25

_SEX_LABELS: dict[Sex, str] = {
    Sex.BOTH: "BTSX — Both sexes",
    Sex.MALE: "MLE — Male",
    Sex.FEMALE: "FMLE — Female",
}

_SORT_LABELS: dict[ObservationSort, str] = {
    ObservationSort.COUNTRY_ASC: "Country (A → Z)",
    ObservationSort.COUNTRY_DESC: "Country (Z → A)",
    ObservationSort.YEAR_DESC: "Year (Newest → Oldest)",
    ObservationSort.YEAR_ASC: "Year (Oldest → Newest)",
    ObservationSort.VALUE_DESC: "Value (Highest → Lowest)",
    ObservationSort.VALUE_ASC: "Value (Lowest → Highest)",
    ObservationSort.INDICATOR_ASC: "Indicator (A → Z)",
    ObservationSort.OUTLIERS_FIRST: "IQR Outliers First",
}


class ObservationRepositoryProtocol(Protocol):
    """Minimal repository contract required by ObservationService (enables FakeRepository in tests)."""

    def find(
        self,
        criteria: ObservationCriteria,
        *,
        limit: int,
        offset: int,
    ) -> list[ObservationListItem]: ...

    def count(self, criteria: ObservationCriteria) -> int: ...

    def list_countries(self) -> list[Option]: ...

    def list_country_infos(
        self,
        *,
        region: str | None = None,
        subregion: str | None = None,
    ) -> list[CountryInfo]: ...

    def list_indicators(self) -> list[Option]: ...

    def list_indicator_infos(self) -> list[IndicatorInfo]: ...

    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def list_regions(self) -> list[Option]: ...

    def list_subregions(self) -> list[str]: ...


@dataclass(frozen=True)
class ObservationPage:
    """One page of observations plus precomputed pagination metadata for templates."""

    items: list[ObservationListItem]
    number: int
    size: int
    total_items: int

    @property
    def total_pages(self) -> int:
        # An empty result is still shown as "page 1 of 1".
        return max(1, math.ceil(self.total_items / self.size))

    @property
    def has_previous(self) -> bool:
        return self.number > 1

    @property
    def has_next(self) -> bool:
        return self.number < self.total_pages


class ObservationService:
    """Orchestrates observation queries and pagination rules without any HTTP dependencies."""

    def __init__(
        self,
        repository: ObservationRepositoryProtocol,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> None:
        if page_size < 1:
            raise ValueError(f"page_size must be at least 1, got {page_size}")
        self._repository = repository
        self._page_size = page_size

    def get_page(
        self,
        criteria: ObservationCriteria,
        number: int = 1,
    ) -> ObservationPage:
        """Return 1-based page ``number`` of observations matching ``criteria``."""
        if number < 1:
            raise ValueError(f"page numbers start at 1, got {number}")

        items = self._repository.find(
            criteria,
            limit=self._page_size,
            offset=(number - 1) * self._page_size,
        )
        return ObservationPage(
            items=items,
            number=number,
            size=self._page_size,
            total_items=self._repository.count(criteria),
        )

    def get_filter_options(self) -> FilterOptions:
        """Return all lookup lists needed to render the filter form."""
        return FilterOptions(
            countries=self._repository.list_countries(),
            indicators=self._repository.list_indicators(),
            regions=self._repository.list_regions(),
            sexes=[Option(value=sex.value, label=_SEX_LABELS[sex]) for sex in Sex],
            sort_options=[
                Option(value=sort.value, label=_SORT_LABELS[sort])
                for sort in ObservationSort
            ],
        )

    def list_regions(self) -> list[str]:
        """Return distinct region names for the REST reference API."""
        return [opt.value for opt in self._repository.list_regions()]

    def list_subregions(self) -> list[str]:
        """Return distinct UN geoscheme subregions inside Sub-Saharan Africa."""
        return self._repository.list_subregions()

    def list_countries(
        self,
        region: str | None = None,
        subregion: str | None = None,
    ) -> list[CountryInfo]:
        """Return countries filtered by optional region or subregion."""
        return self._repository.list_country_infos(region=region, subregion=subregion)

    def list_indicators(self) -> list[IndicatorInfo]:
        """Return all indicators available in the catalog."""
        return self._repository.list_indicator_infos()

    def get_indicator(self, code: str) -> IndicatorInfo:
        """Return one indicator's metadata or raise UnknownIndicatorError."""
        info = self._repository.find_indicator(code)
        if info is None:
            raise UnknownIndicatorError(f"unknown indicator {code!r}")
        return info
