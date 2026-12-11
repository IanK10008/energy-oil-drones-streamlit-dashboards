"""Derived measures used by the views: summaries of the reference range, event windows, rank
correlations and regional summaries.

All functions are pure pandas/numpy so that they can be tested without Streamlit and cached by the app.
Nothing here changes the record-level datasets that the CSV downloads export.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from oil_src.data import PERIODS, POSITIONS, REGIONS

# The three events: label -> start day (day 0), end day (None while the event continues), and the first and last
# week-ending dates of its window.  COVID-19 ends on 5 May 2023, when the WHO Director-General declared that it was
# no longer a public health emergency of international concern; the two conflicts continue to the latest week.
EVENTS = {
    "COVID-19": {"start": "2020-03-11", "end": "2023-05-05", "first": "2020-03-13", "last": "2023-05-05"},
    "Russia-Ukraine war": {"start": "2022-02-24", "end": None, "first": "2022-02-25", "last": "2026-09-25"},
    "US-Iran conflict 2026": {"start": "2026-02-28", "end": None, "first": "2026-03-06", "last": "2026-09-25"},
}
EVENT_LABELS = list(EVENTS)


def event_window(label: str) -> tuple[str, str]:
    """First and last week-ending date of one event window."""
    return EVENTS[label]["first"], EVENTS[label]["last"]


def continuous(labels: list[str]) -> bool:
    """True when the selected event windows join into one unbroken stretch of weeks (they overlap or touch)."""
    spans = sorted(event_window(label) for label in labels)
    reach = None
    for first, last in spans:
        if reach is not None and pd.Timestamp(first) > pd.Timestamp(reach) + pd.Timedelta(days=7):
            return False
        reach = last if reach is None else max(reach, last)
    return True


def span_of(labels: list[str]) -> tuple[str, str]:
    """Start day of the earliest selected event and last week of the latest selected event."""
    return min(EVENTS[label]["start"] for label in labels), max(EVENTS[label]["last"] for label in labels)


DEVIATION_BINS = [-100, -15, -10, -5, 0, 5, 10, 1000]
DEVIATION_LABELS = ["-15% or lower", "-15% to -10%", "-10% to -5%", "-5% to 0%",
                    "0% to +5%", "+5% to +10%", "+10% or higher"]


def spearman(x: pd.Series, y: pd.Series) -> tuple[float, int]:
    """Spearman rank correlation of two aligned series (pairs with a missing value are dropped)."""
    pairs = pd.concat([x, y], axis=1).dropna()
    n = len(pairs)
    if n < 3 or pairs.iloc[:, 0].nunique() < 2 or pairs.iloc[:, 1].nunique() < 2:
        return float("nan"), n
    ranks = pairs.rank()
    return float(np.corrcoef(ranks.iloc[:, 0], ranks.iloc[:, 1])[0, 1]), n


def strength(r: float) -> str:
    if r is None or np.isnan(r):
        return "not available"
    size = abs(r)
    for limit, label in ((0.2, "very weak or none"), (0.4, "weak"), (0.6, "moderate"), (0.8, "strong")):
        if size < limit:
            return label
    return "very strong"


def year_summary(product: pd.DataFrame) -> dict:
    """Latest value, latest deviation and the number of weeks below or above the range for one product-year."""
    product = product.sort_values("date")
    last = product.iloc[-1]
    counts = product["position"].value_counts()
    return {
        "latest_date": last["date"], "latest_stock": last["stock_mbbl"], "latest_deviation": last["deviation_pct"],
        "latest_min": last["ref_min_mbbl"], "latest_max": last["ref_max_mbbl"], "latest_position": last["position"],
        "weeks": len(product),
        "below": int(counts.get(POSITIONS[0], 0)), "above": int(counts.get(POSITIONS[2], 0)),
    }


def product_overview(stocks: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    """One row per product for the selected weeks, used to compare the products side by side."""
    rows = []
    for product, frame in stocks.loc[stocks["date"].between(start, end)].groupby("product", sort=False):
        s = year_summary(frame)
        rows.append({
            "Product": product,
            "Latest week": s["latest_date"],
            "Stock (million barrels)": round(s["latest_stock"], 1),
            "2019-2025 range for that week (million barrels)": f"{s['latest_min']:.1f} to {s['latest_max']:.1f}",
            "Difference from the 2019-2025 mean (%)": round(s["latest_deviation"], 1),
            "Weeks below the range": f"{s['below']} of {s['weeks']}",
            "Weeks above the range": f"{s['above']} of {s['weeks']}",
        })
    return pd.DataFrame(rows)


def band_years(stocks: pd.DataFrame, product: str) -> pd.DataFrame:
    """For each week of the year, the reference year (2019-2025) that set the highest and the lowest stock of the
    grey band of view 1."""
    reference = stocks.loc[(stocks["product"] == product) & stocks["year"].between(2019, 2025)]
    wide = reference.pivot_table(index="week_of_year", columns="year", values="stock_mbbl")
    return pd.DataFrame({"week_of_year": wide.index, "high_year": wide.idxmax(axis=1).astype(int).values,
                         "low_year": wide.idxmin(axis=1).astype(int).values})


def band_year_counts(years: pd.DataFrame) -> pd.DataFrame:
    """Number of weeks of the year in which each reference year set the top or the bottom of the band."""
    table = pd.DataFrame({"Reference year": range(2019, 2026)})
    table["Weeks as the highest (top of the band)"] = table["Reference year"].map(
        years["high_year"].value_counts()).fillna(0).astype(int)
    table["Weeks as the lowest (bottom of the band)"] = table["Reference year"].map(
        years["low_year"].value_counts()).fillna(0).astype(int)
    return table


def event_table(buffer: pd.DataFrame) -> pd.DataFrame:
    """Change of the Strategic Petroleum Reserve and of commercial crude stocks in each event window."""
    wide = buffer.pivot(index="date", columns="stock_type", values="stock_mbbl").sort_index()
    spr, commercial = wide["Strategic Petroleum Reserve"], wide["Commercial crude oil"]
    rows = []
    for label in EVENTS:
        first, last = event_window(label)
        before = spr.loc[:first].index[-2]  # the week before the window opens
        window = spr.loc[first:last]
        weekly = spr.diff().loc[first:last]
        rows.append({
            "Event window": label,
            "Weeks": f"{first} to {last}" + ("" if EVENTS[label]["end"] else " (continuing)"),
            "SPR before the window": round(spr.loc[before], 1),
            "SPR at the end of the window": round(spr.loc[last], 1),
            "SPR change": round(spr.loc[last] - spr.loc[before], 1),
            "Largest weekly SPR fall": round(-weekly.min(), 1) if weekly.min() < 0 else 0.0,
            "Commercial crude before the window": round(commercial.loc[before], 1),
            "Commercial crude, highest in the window": round(commercial.loc[first:last].max(), 1),
        })
    return pd.DataFrame(rows)


def phase_table(buffer: pd.DataFrame) -> pd.DataFrame:
    """Change of the Strategic Petroleum Reserve in each period (phase), which do not overlap, so the changes add up
    to the change over the whole window."""
    wide = buffer.pivot(index="date", columns="stock_type", values="stock_mbbl").sort_index()
    spr = wide["Strategic Petroleum Reserve"]
    rows = []
    for label, first, last in PERIODS:
        if first not in spr.index or last not in spr.index:
            continue
        position = spr.index.get_loc(first)
        before = spr.index[position - 1] if position > 0 else first
        weekly = spr.diff().loc[first:last]
        rows.append({
            "Period": label,
            "Weeks": f"{first} to {last}",
            "SPR at the start": round(spr.loc[before], 1),
            "SPR at the end": round(spr.loc[last], 1),
            "SPR change": round(spr.loc[last] - spr.loc[before], 1),
            "Largest weekly SPR fall": round(-weekly.min(), 1) if weekly.min() < 0 else 0.0,
        })
    return pd.DataFrame(rows)


def deviation_groups(frame: pd.DataFrame) -> pd.DataFrame:
    """Mean weekly Brent and WTI price for groups of weeks with a similar deviation from the reference mean."""
    groups = pd.cut(frame["deviation_pct"], DEVIATION_BINS, labels=DEVIATION_LABELS)
    table = frame.groupby(groups, observed=True).agg(
        weeks=("brent_usd_bbl", "size"), brent=("brent_usd_bbl", "mean"), wti=("wti_usd_bbl", "mean")).reset_index()
    table.columns = ["Difference of the stock from the 2019-2025 mean", "Weeks",
                     "Mean Brent price ($ per barrel)", "Mean WTI price ($ per barrel)"]
    table["Mean Brent price ($ per barrel)"] = table["Mean Brent price ($ per barrel)"].round(1)
    table["Mean WTI price ($ per barrel)"] = table["Mean WTI price ($ per barrel)"].round(1)
    return table


GROUP_ORDER = ["Before COVID-19", "COVID-19", "Russia-Ukraine war", "US-Iran conflict"]
GROUP_OF_EVENT = dict(zip(EVENT_LABELS, GROUP_ORDER[1:]))


def events_under_way(date: str) -> list[str]:
    """Names of the events whose window contains one week-ending date, oldest event first."""
    return [GROUP_OF_EVENT[label] for label in EVENT_LABELS
            if EVENTS[label]["first"] <= date <= EVENTS[label]["last"]]


def week_groups(dates: pd.Series, selected: list[str] | None = None) -> pd.Series:
    """Colour group of each week for view 3: the latest event to have begun among the events under way.

    Only the selected events count when some are selected, so a reader who clicks COVID-19 alone sees no
    Russia-Ukraine colour; weeks outside every event window belong to 'Before COVID-19'."""
    pool = [label for label in EVENT_LABELS if label in (selected or [])] or EVENT_LABELS

    def group(date: str) -> str:
        for label in reversed(pool):
            if EVENTS[label]["first"] <= date <= EVENTS[label]["last"]:
                return GROUP_OF_EVENT[label]
        for label in reversed(EVENT_LABELS):
            if EVENTS[label]["first"] <= date <= EVENTS[label]["last"]:
                return GROUP_OF_EVENT[label]
        return GROUP_ORDER[0]
    return dates.map(group)


def period_table(frame: pd.DataFrame, column: str = "period", order: list[str] | None = None) -> pd.DataFrame:
    """Mean deviation, mean Brent and WTI price and the rank correlations inside each group of weeks.

    The groups are the five non-overlapping periods of the data by default, or the colour groups of view 3."""
    rows = []
    for label in order or [name for name, _, _ in PERIODS]:
        part = frame.loc[frame[column] == label]
        if part.empty:
            continue
        r_brent, n = spearman(part["deviation_pct"], part["brent_usd_bbl"])
        r_wti, _ = spearman(part["deviation_pct"], part["wti_usd_bbl"])
        rows.append({
            "Period": label, "Weeks": n,
            "Mean difference from the 2019-2025 mean (%)": round(part["deviation_pct"].mean(), 1),
            "Mean Brent price ($ per barrel)": round(part["brent_usd_bbl"].mean(), 1),
            "Spearman correlation with Brent within the period": "n/a" if np.isnan(r_brent) else f"{r_brent:+.2f}",
            "Mean WTI price ($ per barrel)": round(part["wti_usd_bbl"].mean(), 1),
            "Spearman correlation with WTI within the period": "n/a" if np.isnan(r_wti) else f"{r_wti:+.2f}",
        })
    return pd.DataFrame(rows)


def regional_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """Deviation from the reference mean, regions in rows and weeks in columns."""
    matrix = frame.pivot(index="region", columns="date", values="deviation_pct")
    return matrix.reindex([r for r in REGIONS if r in matrix.index])


def regional_summary(frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for region in REGIONS:
        part = frame.loc[frame["region"] == region].sort_values("date")
        if part.empty:
            continue
        last = part.iloc[-1]
        rows.append({
            "Region": region,
            "Latest week": last["date"],
            "Stock (million barrels)": round(last["stock_mbbl"], 1),
            "Difference from the 2019-2025 mean (million barrels)": round(last["stock_mbbl"] - last["ref_mean_mbbl"], 1),
            "Difference from the 2019-2025 mean (%)": round(last["deviation_pct"], 1),
            "Weeks below the range": f"{int((part['position'] == POSITIONS[0]).sum())} of {len(part)}",
            "Weeks above the range": f"{int((part['position'] == POSITIONS[2]).sum())} of {len(part)}",
        })
    return pd.DataFrame(rows)


def regional_barrel_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Per region over the weeks shown, in million barrels: the mean stock, the lowest stock, the week of the lowest
    stock, the lowest difference from the 2019-2025 mean and the number of weeks below the range."""
    rows = []
    for region in REGIONS:
        part = frame.loc[frame["region"] == region].sort_values("date")
        if part.empty:
            continue
        lowest = part.loc[part["stock_mbbl"].idxmin()]
        rows.append({
            "Region": region,
            "Mean stock (million barrels)": round(part["stock_mbbl"].mean(), 1),
            "Lowest stock (million barrels)": round(lowest["stock_mbbl"], 1),
            "Week of the lowest stock": lowest["date"],
            "Lowest difference from the 2019-2025 mean (million barrels)": round(
                (part["stock_mbbl"] - part["ref_mean_mbbl"]).min(), 1),
            "Weeks below the range": f"{int((part['position'] == POSITIONS[0]).sum())} of {len(part)}",
        })
    return pd.DataFrame(rows)
