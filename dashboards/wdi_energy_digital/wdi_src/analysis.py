"""Derived measures used by the views: period changes, groups, correlations and ranks.

All functions are pure pandas/numpy so they can be tested without Streamlit and
cached by the app.  Nothing here changes the record-level panel that is exported
by the CSV downloads.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


# Energy-side measures: label -> (panel column, change method, axis unit)
ENERGY_MEASURES = {
    "Coal share reduction": ("coal_share_pct", "reduction_pp", "% (difference in share)"),
    "Electricity use growth": ("electricity_kwh_per_capita", "pct", "% change"),
}
# Digital-side measures: label -> (panel column, change method, axis unit)
DIGITAL_MEASURES = {
    "ICT service exports": ("ict_service_exports_pct", "pp", "% (difference in share)"),
    "Secure Internet servers": ("secure_servers_per_million", "log10", "log10 points"),
    "Internet users": ("internet_users_pct", "pp", "% (difference in share)"),
}
# Map measures: label -> (panel column, unit, higher value means stronger readiness?)
MAP_MEASURES = {
    "Coal share of electricity production": ("coal_share_pct", "Percentage of total electricity production", False),
    "Electric power consumption": ("electricity_kwh_per_capita", "Kilowatt-hours per person (per capita)", True),
    "ICT service exports": ("ict_service_exports_pct", "Percentage of total service exports (balance of payments basis)", True),
    "Secure Internet servers": ("secure_servers_per_million", "Secure servers per one million people", True),
    "Individuals using the Internet": ("internet_users_pct", "Percentage of the population", True),
}
TRANSITION_GROUPS = [
    "Cut coal share by 5+ points",
    "Little change (within 5 points)",
    "Raised coal share by 5+ points",
    "No coal power",
    "No coal data",
]
ENERGY_PERIOD = (2015, 2021)   # widest period with near-complete coal coverage
AI_ERA_PERIOD = (2021, 2024)   # public generative-AI tools arrived in late 2022
LEAD_FIRST = (2015, 2018)      # symmetric three-year windows for the lead-lag check
LEAD_SECOND = (2018, 2021)


def _wide(panel: pd.DataFrame, column: str) -> pd.DataFrame:
    return panel.pivot(index="country_code", columns="year", values=column)


def period_change(panel: pd.DataFrame, column: str, method: str, start: int, end: int) -> pd.Series:
    """Change in one indicator between two years, per country (missing if an endpoint is missing)."""
    wide = _wide(panel, column)
    if start not in wide or end not in wide:
        return pd.Series(dtype="float64")
    first, last = wide[start], wide[end]
    if method == "pp":
        change = last - first
    elif method == "reduction_pp":
        change = first - last
        # A country with no coal power at both ends cannot reduce it.
        change[(first == 0) & (last == 0)] = np.nan
    elif method == "pct":
        change = (last / first.where(first > 0) - 1) * 100
    elif method == "log10":
        change = np.log10(last.where(last > 0) / first.where(first > 0))
    else:
        raise ValueError(f"Unknown change method {method}")
    return change.astype("float64").dropna()


def country_info(panel: pd.DataFrame) -> pd.DataFrame:
    info = panel.sort_values("year").groupby("country_code")[["country", "region", "income_group"]].last()
    gdp = _wide(panel, "gdp_per_capita_ppp")
    info["log_gdp_start"] = np.log10(gdp.get(ENERGY_PERIOD[0]))
    return info


def change_table(panel: pd.DataFrame, energy_label: str, digital_label: str) -> pd.DataFrame:
    """Energy change 2015-2021 against AI-era digital change 2021-2024, one row per country."""
    e_col, e_method, _ = ENERGY_MEASURES[energy_label]
    d_col, d_method, _ = DIGITAL_MEASURES[digital_label]
    frame = pd.DataFrame({
        "energy_change": period_change(panel, e_col, e_method, *ENERGY_PERIOD),
        "digital_change": period_change(panel, d_col, d_method, *AI_ERA_PERIOD),
    }).dropna()
    return frame.join(country_info(panel), how="left").reset_index()


def spearman(x: pd.Series, y: pd.Series, control: pd.Series | None = None) -> tuple[float, int]:
    """Spearman rank correlation; optionally partial, removing a linear effect of the control's rank."""
    frame = pd.DataFrame({"x": x, "y": y})
    if control is not None:
        frame["z"] = control
    frame = frame.dropna()
    n = len(frame)
    if n < 8:
        return float("nan"), n
    ranks = frame.rank()
    if control is not None:
        z = np.column_stack([np.ones(n), ranks["z"].to_numpy()])
        for name in ("x", "y"):
            beta, *_ = np.linalg.lstsq(z, ranks[name].to_numpy(), rcond=None)
            ranks[name] = ranks[name].to_numpy() - z @ beta
    r = float(np.corrcoef(ranks["x"], ranks["y"])[0, 1])
    return round(r, 3), n


def transition_groups(panel: pd.DataFrame) -> pd.Series:
    """Classify each country by its coal-share change 2015-2021."""
    wide = _wide(panel, "coal_share_pct")
    first, last = wide.get(ENERGY_PERIOD[0]), wide.get(ENERGY_PERIOD[1])
    change = last - first
    groups = pd.Series(TRANSITION_GROUPS[4], index=wide.index)
    groups[(change <= -5)] = TRANSITION_GROUPS[0]
    groups[change.abs() < 5] = TRANSITION_GROUPS[1]
    groups[(change >= 5)] = TRANSITION_GROUPS[2]
    groups[(first == 0) & (last == 0)] = TRANSITION_GROUPS[3]
    return groups


def group_trend(panel: pd.DataFrame, digital_label: str, start: int, end: int) -> pd.DataFrame:
    """Median index (start year = 100) of a digital measure by energy-transition group."""
    column = DIGITAL_MEASURES[digital_label][0]
    wide = _wide(panel, column)
    years = [y for y in wide.columns if start <= y <= end]
    base = wide[start].where(wide[start] > 0)
    index = wide[years].div(base, axis=0) * 100
    index["group"] = transition_groups(panel)
    index = index.dropna(subset=[start])
    long = index.melt(id_vars="group", var_name="year", value_name="index").dropna()
    trend = long.groupby(["group", "year"], as_index=False)["index"].median()
    counts = index.groupby("group").size().rename("countries")
    trend = trend.merge(counts, left_on="group", right_index=True)
    trend["year"] = trend["year"].astype(int)
    return trend


def group_summary(trend: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """Median index at the end of the selected period, per group, for the table."""
    last = trend.loc[trend["year"] == end, ["group", "index", "countries"]].round({"index": 1})
    last = last.rename(columns={"group": "Energy-transition group (2015-2021)",
                                "index": f"Median index in {end} ({start} = 100)",
                                "countries": "Countries"})
    order = {name: i for i, name in enumerate(TRANSITION_GROUPS)}
    return last.sort_values("Energy-transition group (2015-2021)", key=lambda s: s.map(order)).reset_index(drop=True)


def lead_lag(panel: pd.DataFrame, energy_label: str, control_income: bool) -> pd.DataFrame:
    """Compare 'energy change first' with 'digital change first' for every digital measure."""
    e_col, e_method, _ = ENERGY_MEASURES[energy_label]
    control = country_info(panel)["log_gdp_start"] if control_income else None
    rows = []
    for d_label, (d_col, d_method, _) in DIGITAL_MEASURES.items():
        pairs = {
            "Energy change first (energy 2015-18 -> digital 2018-21)":
                (period_change(panel, e_col, e_method, *LEAD_FIRST),
                 period_change(panel, d_col, d_method, *LEAD_SECOND)),
            "Digital change first (digital 2015-18 -> energy 2018-21)":
                (period_change(panel, d_col, d_method, *LEAD_FIRST),
                 period_change(panel, e_col, e_method, *LEAD_SECOND)),
            "AI era (energy 2015-21 -> digital 2021-24)":
                (period_change(panel, e_col, e_method, *ENERGY_PERIOD),
                 period_change(panel, d_col, d_method, *AI_ERA_PERIOD)),
        }
        for ordering, (earlier, later) in pairs.items():
            r, n = spearman(earlier, later, control)
            rows.append({"Digital measure": d_label, "Ordering": ordering,
                         "Spearman r": r, "Countries": n})
    return pd.DataFrame(rows)


def readiness_ranks(panel: pd.DataFrame, map_label: str, year: int) -> pd.DataFrame:
    """Percentile rank (0-100) of the selected measure among countries reporting in that year."""
    column, unit, higher_is_better = MAP_MEASURES[map_label]
    frame = panel.loc[panel["year"] == year, ["country_code", "country", "region", column]].dropna()
    # Lower coal share counts as stronger readiness, so rank it in reverse.
    ordered = frame[column] if higher_is_better else -frame[column]
    frame["readiness_percentile"] = (ordered.rank(pct=True, method="average") * 100).round(1)
    frame = frame.rename(columns={column: "value"})
    frame["unit"] = unit
    return frame.sort_values("readiness_percentile", ascending=False).reset_index(drop=True)
