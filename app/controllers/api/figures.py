"""Server-built Plotly figure builders for the statistical analysis REST API.

Figures belong strictly to the presentation layer: services compute statistics
and know nothing about colors, traces, or axis styling.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import plotly.graph_objects as go

from app.domain import GroupComparison, RelationshipResult, TrendsResult

# Soft luminous serious earth-clinical palette matching sandstone UI accents
_PALETTE = (
    "#85b8ad",
    "#d18678",
    "#8faed1",
    "#d4b483",
    "#ab9ec9",
    "#94ba92",
    "#c99487",
    "#9ea9b8",
)


def _axis_label(name: str, unit: str | None, *, is_log10: bool = False) -> str:
    prefix = "log10(" if is_log10 else ""
    suffix = ")" if is_log10 else ""
    base = f"{prefix}{name}{suffix}"
    if not unit:
        return base
    if len(base) + len(unit) > 36:
        return f"{base}<br>({unit})"
    return f"{base} ({unit})"


def _base_layout(
    *,
    x_title: str,
    y_title: str,
    title: str,
) -> dict[str, Any]:
    return {
        "title": {
            "text": title,
            "font": {"size": 14, "color": "#f1f3f6", "family": "Plus Jakarta Sans, sans-serif"},
            "x": 0.02,
            "xanchor": "left",
        },
        "font": {"color": "#adb6c4", "family": "Plus Jakarta Sans, sans-serif", "size": 12},
        "paper_bgcolor": "#1d232c",
        "plot_bgcolor": "#14181f",
        "xaxis": {
            "title": {"text": x_title, "font": {"color": "#dce2eb"}},
            "automargin": True,
            "gridcolor": "rgba(232, 224, 212, 0.07)",
            "zerolinecolor": "rgba(232, 224, 212, 0.16)",
            "tickfont": {"color": "#adb6c4"},
        },
        "yaxis": {
            "title": {"text": y_title, "font": {"color": "#dce2eb"}},
            "automargin": True,
            "gridcolor": "rgba(232, 224, 212, 0.07)",
            "zerolinecolor": "rgba(232, 224, 212, 0.16)",
            "tickfont": {"color": "#adb6c4"},
        },
        "margin": {"l": 64, "r": 24, "t": 54, "b": 60},
        "legend": {
            "orientation": "h",
            "y": -0.22,
            "font": {"color": "#dce2eb"},
        },
        "hoverlabel": {
            "bgcolor": "#252c38",
            "bordercolor": "rgba(232,224,212,0.2)",
            "font": {"color": "#f1f3f6", "family": "Plus Jakarta Sans, sans-serif"},
        },
    }


def box_plot(comparison: GroupComparison) -> dict[str, Any]:
    """Build a Plotly box plot with all country points overlaid per group."""
    fig = go.Figure()
    for idx, grp in enumerate(comparison.groups):
        color = _PALETTE[idx % len(_PALETTE)]
        fig.add_trace(
            go.Box(
                y=list(grp.values),
                name=grp.group,
                text=list(grp.country_names),
                boxpoints="all",
                jitter=0.35,
                pointpos=-1.6,
                marker={"color": color, "size": 7, "opacity": 0.9},
                line={"color": color, "width": 2},
                hovertemplate="<b>%{text}</b><br>%{y:.2f}<extra>%{fullData.name}</extra>",
            )
        )

    fig.update_layout(
        **_base_layout(
            x_title=comparison.group_by.replace("_", " ").title(),
            y_title=_axis_label(comparison.indicator.name, comparison.indicator.unit),
            title=(
                f"{comparison.indicator.name} by {comparison.group_by.replace('_', ' ')} "
                f"({comparison.first_year}–{comparison.last_year})"
            ),
        )
    )
    return fig.to_dict()


def trend_lines(result: TrendsResult) -> dict[str, Any]:
    """Build a Plotly scatter + OLS fitted line figure for per-country trends."""
    fig = go.Figure()
    for idx, trend in enumerate(result.trends):
        color = _PALETTE[idx % len(_PALETTE)]
        years = [p.year for p in trend.points]
        values = [p.value for p in trend.points]
        x_line = [min(years), max(years)]
        y_line = [trend.intercept + trend.slope.value * yr for yr in x_line]

        fig.add_trace(
            go.Scatter(
                x=years,
                y=values,
                mode="markers",
                name=trend.country_name,
                legendgroup=trend.country_iso3,
                marker={"color": color, "size": 6.5, "opacity": 0.8},
                hovertemplate=f"<b>{trend.country_name}</b> (%{{x}}): %{{y:.2f}}<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line,
                mode="lines",
                name=f"{trend.country_name} OLS ({trend.slope.value:+.2f}/yr)",
                legendgroup=trend.country_iso3,
                showlegend=False,
                line={"color": color, "width": 2.6, "dash": "solid"},
                hoverinfo="skip",
            )
        )

    fig.update_layout(
        **_base_layout(
            x_title="Year",
            y_title=_axis_label(result.indicator.name, result.indicator.unit),
            title=(
                f"{result.indicator.name} — OLS Linear Trends "
                f"({result.first_year}–{result.last_year})"
            ),
        )
    )
    return fig.to_dict()


def scatter_with_line(result: RelationshipResult) -> dict[str, Any]:
    """Build a Plotly scatter plot grouped by subregion with an overlaid OLS line."""
    fig = go.Figure()
    by_group: dict[str, list[Any]] = defaultdict(list)
    for pt in result.points:
        by_group[pt.group].append(pt)

    for idx, group_name in enumerate(sorted(by_group)):
        pts = by_group[group_name]
        color = _PALETTE[idx % len(_PALETTE)]
        fig.add_trace(
            go.Scatter(
                x=[p.x for p in pts],
                y=[p.y for p in pts],
                mode="markers",
                name=group_name,
                text=[f"{p.country_name} ({p.country_iso3})" for p in pts],
                marker={
                    "color": color,
                    "size": 9,
                    "opacity": 0.9,
                    "line": {"color": "#14141b", "width": 1},
                },
                hovertemplate="<b>%{text}</b><br>x=%{x:.2f}, y=%{y:.2f}<extra>%{fullData.name}</extra>",
            )
        )

    xs = [p.x for p in result.points]
    x_min, x_max = min(xs), max(xs)
    fig.add_trace(
        go.Scatter(
            x=[x_min, x_max],
            y=[
                result.intercept + result.slope.value * x_min,
                result.intercept + result.slope.value * x_max,
            ],
            mode="lines",
            name=f"OLS: y = {result.intercept:.2f} {result.slope.value:+.2f}x",
            line={"color": "#d8c2a5", "width": 2.4, "dash": "dash"},
            hoverinfo="skip",
        )
    )

    fig.update_layout(
        **_base_layout(
            x_title=_axis_label(
                result.x_indicator.name,
                result.x_indicator.unit,
                is_log10=result.x_is_log10,
            ),
            y_title=_axis_label(result.y_indicator.name, result.y_indicator.unit),
            title=(
                f"{result.y_indicator.name} vs. {result.x_indicator.name} "
                f"({result.first_year}–{result.last_year}, n={result.n})"
            ),
        )
    )
    return fig.to_dict()
