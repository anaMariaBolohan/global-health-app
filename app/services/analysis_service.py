"""Statistical analysis service: group comparisons, per-country OLS trends, and confounding."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from statistics import fmean, median
from typing import Protocol

import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from app.domain import (
    CountryTrend,
    CountryValue,
    GroupComparison,
    GroupComparisonQuery,
    GroupStats,
    IndicatorInfo,
    RelationshipQuery,
    RelationshipResult,
    ScatterPoint,
    SlopeEstimate,
    StatisticalTest,
    TrendsQuery,
    TrendsResult,
    YearValue,
)
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.models import Sex
from app.services.analysis_table import LOG10_INDICATORS, analysis_table, apply_log10

DEFAULT_FIRST_YEAR = 2015
DEFAULT_LAST_YEAR = 2019
DEFAULT_TREND_FIRST_YEAR = 2000
DEFAULT_TREND_LAST_YEAR = 2024
VALID_GROUP_BY = frozenset({"subregion", "income_group", "region"})
MIN_COUNTRIES_PER_GROUP = 3
MIN_YEARS_FOR_TREND = 3
MAX_TREND_COUNTRIES = 8
MIN_PAIRS_FOR_RELATIONSHIP = 5


class AnalysisRepositoryProtocol(Protocol):
    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def country_means(
        self,
        indicator_codes: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
        group_by: str = "subregion",
    ) -> list[CountryValue]: ...

    def yearly_values(
        self,
        indicator_code: str,
        country_iso3s: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
    ) -> list[YearValue]: ...


def _validate_year_range(first_year: int, last_year: int) -> None:
    if first_year > last_year:
        raise InvalidQueryError(f"first_year {first_year} is after last_year {last_year}")


def _rank_group_test(values_per_group: list[list[float]]) -> StatisticalTest:
    """Mann-Whitney U for 2 groups; Kruskal-Wallis H for 3 or more groups."""
    if len(values_per_group) == 2:
        res = stats.mannwhitneyu(*values_per_group, alternative="two-sided")
        return StatisticalTest("Mann-Whitney U", float(res.statistic), float(res.pvalue))
    res = stats.kruskal(*values_per_group)
    return StatisticalTest("Kruskal-Wallis H", float(res.statistic), float(res.pvalue))


def _slope_from_fit(fit: object, term: str) -> SlopeEstimate:
    ci_low, ci_high = fit.conf_int().loc[term]  # type: ignore[attr-defined]
    return SlopeEstimate(
        value=float(fit.params[term]),  # type: ignore[attr-defined]
        ci_low=float(ci_low),
        ci_high=float(ci_high),
    )


def _fit_country_trend(points: tuple[YearValue, ...]) -> CountryTrend:
    df = pd.DataFrame(
        {
            "year": [p.year for p in points],
            "value": [p.value for p in points],
        }
    )
    fit = smf.ols("value ~ year", data=df).fit()
    return CountryTrend(
        country_iso3=points[0].country_iso3,
        country_name=points[0].country_name,
        n=len(points),
        slope=_slope_from_fit(fit, "year"),
        intercept=float(fit.params["Intercept"]),
        points=points,
    )


class AnalysisService:
    """Runs statistical comparisons, OLS trends, and correlation/confounding analyses."""

    def __init__(self, repository: AnalysisRepositoryProtocol) -> None:
        self._repository = repository

    def _require_indicator(self, code: str) -> IndicatorInfo:
        info = self._repository.find_indicator(code)
        if info is None:
            raise UnknownIndicatorError(f"unknown indicator {code!r}")
        return info

    def compare_groups(self, query: GroupComparisonQuery) -> GroupComparison:
        """Compare country means across 2+ groups using Mann-Whitney U or Kruskal-Wallis H."""
        _validate_year_range(query.first_year, query.last_year)
        if query.group_by not in VALID_GROUP_BY:
            raise InvalidQueryError(
                f"group_by must be one of {sorted(VALID_GROUP_BY)}, got {query.group_by!r}"
            )
        if len(query.groups) < 2:
            raise InvalidQueryError("choose at least two groups to compare")

        indicator = self._require_indicator(query.indicator_code)
        rows = self._repository.country_means(
            [query.indicator_code],
            query.first_year,
            query.last_year,
            sex=Sex.BOTH,
            group_by=query.group_by,
        )

        grouped: dict[str, list[CountryValue]] = defaultdict(list)
        wanted = set(query.groups)
        for row in rows:
            if row.group in wanted:
                grouped[row.group].append(row)

        group_stats: list[GroupStats] = []
        values_lists: list[list[float]] = []
        for group_name in query.groups:
            members = grouped.get(group_name, [])
            if len(members) < MIN_COUNTRIES_PER_GROUP:
                raise InvalidQueryError(
                    f"group {group_name!r} has only {len(members)} countries with data "
                    f"(need at least {MIN_COUNTRIES_PER_GROUP})"
                )
            vals = [m.value for m in members]
            values_lists.append(vals)
            group_stats.append(
                GroupStats(
                    group=group_name,
                    n=len(vals),
                    mean=float(fmean(vals)),
                    median=float(median(vals)),
                    country_names=tuple(m.country_name for m in members),
                    values=tuple(vals),
                )
            )

        test = _rank_group_test(values_lists)
        return GroupComparison(
            indicator=indicator,
            first_year=query.first_year,
            last_year=query.last_year,
            group_by=query.group_by,
            groups=tuple(group_stats),
            test=test,
        )

    def trends(self, query: TrendsQuery) -> TrendsResult:
        """Fit an OLS linear trend (value ~ year) per country over [first_year, last_year]."""
        _validate_year_range(query.first_year, query.last_year)
        if not query.country_iso3s:
            raise InvalidQueryError("choose at least one country for trend analysis")
        if len(query.country_iso3s) > MAX_TREND_COUNTRIES:
            raise InvalidQueryError(
                f"at most {MAX_TREND_COUNTRIES} countries may be compared at once"
            )

        indicator = self._require_indicator(query.indicator_code)
        rows = self._repository.yearly_values(
            query.indicator_code,
            query.country_iso3s,
            query.first_year,
            query.last_year,
            sex=Sex.BOTH,
        )

        by_iso: dict[str, list[YearValue]] = defaultdict(list)
        for row in rows:
            by_iso[row.country_iso3].append(row)

        fitted: list[CountryTrend] = []
        skipped: list[str] = []
        for iso3 in query.country_iso3s:
            pts = tuple(sorted(by_iso.get(iso3, []), key=lambda p: p.year))
            if len(pts) < MIN_YEARS_FOR_TREND:
                skipped.append(iso3)
            else:
                fitted.append(_fit_country_trend(pts))

        if not fitted:
            raise InvalidQueryError(
                f"no selected country has at least {MIN_YEARS_FOR_TREND} years of data"
            )

        fitted.sort(key=lambda t: t.country_name)
        return TrendsResult(
            indicator=indicator,
            first_year=query.first_year,
            last_year=query.last_year,
            trends=tuple(fitted),
            skipped=tuple(skipped),
        )

    def relationship(self, query: RelationshipQuery) -> RelationshipResult:
        """Measure Pearson r, Spearman rho, OLS slope, and optional controlled OLS slope."""
        _validate_year_range(query.first_year, query.last_year)
        if query.x_code == query.y_code:
            raise InvalidQueryError("x and y must be different indicators")
        if query.control_code and query.control_code in (query.x_code, query.y_code):
            raise InvalidQueryError("control indicator must differ from x and y")

        x_info = self._require_indicator(query.x_code)
        y_info = self._require_indicator(query.y_code)
        ctrl_info = (
            self._require_indicator(query.control_code)
            if query.control_code is not None
            else None
        )

        codes = [query.x_code, query.y_code]
        if query.control_code is not None:
            codes.append(query.control_code)

        rows = self._repository.country_means(
            codes, query.first_year, query.last_year, sex=Sex.BOTH, group_by="subregion"
        )
        wide = analysis_table(rows)
        if wide.empty or query.x_code not in wide.columns or query.y_code not in wide.columns:
            raise InvalidQueryError("insufficient overlapping country observations")

        pairs = pd.DataFrame(index=wide.index)
        x_is_log10 = query.x_code in LOG10_INDICATORS
        ctrl_is_log10 = bool(query.control_code and query.control_code in LOG10_INDICATORS)

        pairs["x"] = apply_log10(wide[query.x_code]) if x_is_log10 else wide[query.x_code]
        pairs["y"] = wide[query.y_code]
        if query.control_code is not None:
            if query.control_code not in wide.columns:
                raise InvalidQueryError(f"no data for control indicator {query.control_code!r}")
            raw_ctrl = wide[query.control_code]
            pairs["control"] = apply_log10(raw_ctrl) if ctrl_is_log10 else raw_ctrl

        pairs = pairs.dropna()
        if len(pairs) < MIN_PAIRS_FOR_RELATIONSHIP:
            raise InvalidQueryError(
                f"need at least {MIN_PAIRS_FOR_RELATIONSHIP} countries with complete data, "
                f"found {len(pairs)}"
            )

        pearson = stats.pearsonr(pairs["x"], pairs["y"])
        spearman = stats.spearmanr(pairs["x"], pairs["y"])
        simple_fit = smf.ols("y ~ x", data=pairs).fit()
        controlled_fit = (
            smf.ols("y ~ x + control", data=pairs).fit()
            if query.control_code is not None
            else None
        )

        scatter_points = tuple(
            ScatterPoint(
                country_iso3=str(idx[0]),
                country_name=str(idx[1]),
                group=str(idx[2]),
                x=float(row["x"]),
                y=float(row["y"]),
            )
            for idx, row in pairs.iterrows()
        )

        return RelationshipResult(
            x_indicator=x_info,
            y_indicator=y_info,
            control_indicator=ctrl_info,
            x_is_log10=x_is_log10,
            control_is_log10=ctrl_is_log10,
            first_year=query.first_year,
            last_year=query.last_year,
            n=len(pairs),
            pearson_r=float(pearson.statistic),
            pearson_p=float(pearson.pvalue),
            spearman_rho=float(spearman.statistic),
            spearman_p=float(spearman.pvalue),
            slope=_slope_from_fit(simple_fit, "x"),
            intercept=float(simple_fit.params["Intercept"]),
            controlled_slope=(
                _slope_from_fit(controlled_fit, "x") if controlled_fit is not None else None
            ),
            points=scatter_points,
        )
