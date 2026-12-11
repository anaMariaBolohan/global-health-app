"""Deterministic synthetic country dataset and fake repository for ML service tests."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

import numpy as np

from app.domain import CountryValue, IndicatorInfo, Sex

INDICATORS: dict[str, IndicatorInfo] = {
    "MALARIA_EST_INCIDENCE": IndicatorInfo(
        code="MALARIA_EST_INCIDENCE",
        name="Estimated malaria incidence",
        unit="per 1,000 at risk",
        category="Malaria burden",
    ),
    "SH.XPD.CHEX.GD.ZS": IndicatorInfo(
        code="SH.XPD.CHEX.GD.ZS",
        name="Current health expenditure (% of GDP)",
        unit="% of GDP",
        category="Health system",
    ),
    "SP.DYN.IMRT.IN": IndicatorInfo(
        code="SP.DYN.IMRT.IN",
        name="Infant mortality rate",
        unit="per 1,000 live births",
        category="Demographics",
    ),
    "NY.GDP.PCAP.CD": IndicatorInfo(
        code="NY.GDP.PCAP.CD",
        name="GDP per capita (current US$)",
        unit="US$",
        category="Socio-economic",
    ),
}

SUBREGIONS = ("West Africa", "East Africa", "Central Africa", "Southern Africa")


class SyntheticAnalysisRepository:
    """In-memory fake AnalysisRepository with ~180 synthetic malaria-endemic countries."""

    def __init__(self, n_countries: int = 180, seed: int = 123) -> None:
        rng = np.random.default_rng(seed)
        self._start_rows: list[CountryValue] = []
        self._end_rows: list[CountryValue] = []

        # Create a clear but noisy relationship so ~35% of countries achieve >= 50 reduction.
        # Majority class is 0, so DummyClassifier(most_frequent) predicts 0 for every country.
        for i in range(n_countries):
            iso3 = f"C{i:02d}" if i < 100 else f"X{i - 100:02d}"
            name = f"Country {i}"
            subregion = SUBREGIONS[i % len(SUBREGIONS)]
            is_high_reducer = i < int(n_countries * 0.35)

            if is_high_reducer:
                health_exp = float(rng.normal(7.5, 1.2))
                imr = float(rng.normal(55.0, 10.0))
                gdp = float(10 ** rng.normal(3.4, 0.2))
                reduction = float(rng.normal(95.0, 15.0))
            else:
                health_exp = float(rng.normal(3.8, 1.1))
                imr = float(rng.normal(95.0, 12.0))
                gdp = float(10 ** rng.normal(2.7, 0.2))
                reduction = float(rng.normal(15.0, 14.0))

            start_inc = max(120.0, float(rng.normal(260.0, 40.0)))
            end_inc = max(5.0, start_inc - reduction)

            self._start_rows.append(
                CountryValue(
                    iso3,
                    name,
                    subregion,
                    "MALARIA_EST_INCIDENCE",
                    Decimal(f"{start_inc:.4f}"),
                )
            )
            # Deliberately leave 10% missing health expenditure to exercise SimpleImputer.
            if i % 10 != 0:
                self._start_rows.append(
                    CountryValue(
                        iso3,
                        name,
                        subregion,
                        "SH.XPD.CHEX.GD.ZS",
                        Decimal(f"{max(1.0, health_exp):.4f}"),
                    )
                )
            self._start_rows.append(
                CountryValue(
                    iso3,
                    name,
                    subregion,
                    "SP.DYN.IMRT.IN",
                    Decimal(f"{max(10.0, imr):.4f}"),
                )
            )
            self._start_rows.append(
                CountryValue(
                    iso3,
                    name,
                    subregion,
                    "NY.GDP.PCAP.CD",
                    Decimal(f"{max(100.0, gdp):.4f}"),
                )
            )
            self._end_rows.append(
                CountryValue(
                    iso3,
                    name,
                    subregion,
                    "MALARIA_EST_INCIDENCE",
                    Decimal(f"{end_inc:.4f}"),
                )
            )

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        return INDICATORS.get(code)

    def country_means(
        self,
        indicator_codes: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
        group_by: str = "subregion",
    ) -> list[CountryValue]:
        wanted = set(indicator_codes)
        source = self._start_rows if first_year < 2010 else self._end_rows
        return [row for row in source if row.indicator_code in wanted]
