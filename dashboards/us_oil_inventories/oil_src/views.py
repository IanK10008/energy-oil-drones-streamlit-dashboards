"""Streamlit views.  Each principal view renders inside ``st.container(key=<view id>)`` with its own
title, unit, source attribution, latest-observation date, controls, outputs and filtered CSV download."""

from __future__ import annotations

import datetime as dt
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from oil_src import analysis as an
from oil_src.data import PERIOD_LABELS, PERIODS, POSITIONS, PRODUCT_SERIES, REGIONAL_PRODUCTS, REGIONS, SERIES_NAMES

PUBLISHER = "U.S. Energy Information Administration (EIA)"
SOURCES = {
    "eia_wstk": "Weekly Stocks of Crude Oil and Petroleum Products (EIA API v2, petroleum/stoc/wstk)",
    "eia_spot": "Spot Prices for Crude Oil and Petroleum Products (EIA API v2, petroleum/pri/spt)",
}
DOWNLOAD_LABEL = "Download filtered data (CSV)"
DATE_LABEL = "Latest observation"
VIEW_TITLES = [
    "Fuel stocks against the 2019-2025 range",
    "Commercial crude oil and the Strategic Petroleum Reserve",
    "Stock position and the Brent and WTI crude oil prices",
    "Regional distillate and jet fuel stocks against the 2019-2025 mean",
    "Regional distillate and jet fuel stocks in million barrels",
]
# The label shown before each title: the two regional views are 4.1 (heatmap in %) and 4.2 (line chart in barrels).
VIEW_LABELS = ["1", "2", "3", "4.1", "4.2"]
UNITS = [
    "million barrels and difference from the 2019-2025 mean in %",
    "million barrels",
    "% difference from the 2019-2025 mean (horizontal axis) and $ per barrel (vertical axis)",
    "% difference from the 2019-2025 mean for the same week",
    "million barrels",
]
PRODUCTS = list(PRODUCT_SERIES.values())
PRODUCT_IDS = {name: sid for sid, name in PRODUCT_SERIES.items()}
YEARS = list(range(2019, 2027))
# Colours: one colour per event, and one colour per period (phase) of view 3; the phase in which COVID-19 and the
# Russia-Ukraine war overlap takes its own colour, and the last phase takes the colour of the US-Iran conflict.
# The event colours differ from the blue stock line of view 1 and the blue and orange areas of view 2.
EVENT_COLOURS = {"COVID-19": "#8e4fb8", "Russia-Ukraine war": "#b8860b", "US-Iran conflict 2026": "#1baf7a"}
PHASE_COLOURS = dict(zip(PERIOD_LABELS, ["#9a9893", "#8e4fb8", "#c0507a", "#b8860b", "#1baf7a"]))
# View 3 colours each week by the latest event to have begun among the events under way, so it reuses the event
# colours of views 1 and 2.
GROUP_COLOURS = dict(zip(an.GROUP_ORDER, ["#9a9893", *EVENT_COLOURS.values()]))
LINE_COLOUR = "#2a78d6"
BAND_COLOUR = "rgba(154, 152, 147, 0.28)"
MEAN_COLOUR = "#6b6a66"
BUFFER_COLOURS = {"Commercial crude oil": "#2a78d6", "Strategic Petroleum Reserve": "#eb6834"}
DIVERGING = [[0.0, "#b52f2f"], [0.25, "#e98b84"], [0.5, "#f0efec"], [0.75, "#86b6ef"], [1.0, "#1c5cab"]]
STRENGTH_TABLE = """
| Absolute value | Strength of association |
|---|---|
| 0.00 to 0.20 | Very weak or none |
| 0.20 to 0.40 | Weak |
| 0.40 to 0.60 | Moderate |
| 0.60 to 0.80 | Strong |
| 0.80 to 1.00 | Very strong |
"""
# Hover boxes: white with a thin border, slightly larger text, and an empty line between groups of lines so that the
# lines do not sit too close together.  Every percentage in a chart is rounded to PCT_DIGITS decimal places.
HOVER_LABEL = {"bgcolor": "white", "bordercolor": "#c3c2b7", "align": "left",
               "font": {"size": 13, "color": "#24231f"}}
GAP = "<br> <br>"
PCT_DIGITS = 1
RECORD_DIGITS = 4


# --------------------------------------------------------------------------- #
# Cached derived data
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def cached_overview(stocks: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    return an.product_overview(stocks, start, end)


@st.cache_data(show_spinner=False)
def cached_band_years(stocks: pd.DataFrame, product: str) -> pd.DataFrame:
    return an.band_years(stocks, product)


@st.cache_data(show_spinner=False)
def cached_events(buffer: pd.DataFrame) -> pd.DataFrame:
    return an.event_table(buffer)


@st.cache_data(show_spinner=False)
def cached_phases(buffer: pd.DataFrame) -> pd.DataFrame:
    return an.phase_table(buffer)


# --------------------------------------------------------------------------- #
# Shared helpers
# --------------------------------------------------------------------------- #
def latest_observation(frame: pd.DataFrame) -> str:
    return pd.to_datetime(frame["date"]).max().date().isoformat()


def note(label: str, text: str) -> None:
    """A short explanation shown directly below the outputs as plain text."""
    st.markdown(f"**{label}:** {text}")


def note_list(label: str, items: list[str]) -> None:
    """A short explanation as a bulleted list, easier to scan than one long paragraph."""
    st.markdown(f"**{label}:**\n\n" + "\n".join(f"- {item}" for item in items))


def pct(value: float) -> str:
    """A signed percentage rounded to PCT_DIGITS decimal places, for example -12.3%."""
    return f"{value:+.{PCT_DIGITS}f}%"


def style_hover(fig: go.Figure) -> go.Figure:
    fig.update_layout(hoverlabel=HOVER_LABEL)
    return fig


RECORD_ROWS = 15
ROW_PIXELS = 35


def records_table(frame: pd.DataFrame, key: str) -> None:
    """Show the filtered records (the rows of the CSV download) in a scrollable table with a row number."""
    with st.expander("**Filtered records**"):
        st.caption(f"{len(frame):,} records match the current selection, and the CSV download contains the same rows. "
                   f"The table shows about {RECORD_ROWS} rows at a time, and the scroll bar reveals the rest. Numbers "
                   f"are shown to at most {RECORD_DIGITS} decimal places. The CSV download keeps the full precision.")
        shown = frame.reset_index(drop=True)
        floats = [c for c in shown.columns if pd.api.types.is_float_dtype(shown[c])]
        shown[floats] = shown[floats].round(RECORD_DIGITS)
        shown.index = shown.index + 1
        st.dataframe(shown, hide_index=False, height=ROW_PIXELS * (RECORD_ROWS + 1) + 3, key=key)


def _flip(key: str) -> None:
    st.session_state[key] = not st.session_state.get(key, True)


def view_header(number: int, series: list[str], sources: list[str], latest: str):
    """Draw the view title with an open/close button and return a footer function that draws the unit, the
    sources and the latest observation just above the download button.  The function returns None when the
    reader has closed the view, and the view then shows its title only."""
    title, unit = VIEW_TITLES[number - 1], UNITS[number - 1]
    key = f"view_{number}_open"
    st.session_state.setdefault(key, True)
    is_open = st.session_state[key]
    heading, toggle = st.columns([8, 1.2], vertical_alignment="center")
    label = VIEW_LABELS[number - 1]
    heading.subheader(f"{label}. {title}", anchor=f"view-{label.replace('.', '-')}")
    toggle.button("Close" if is_open else "Open", icon=":material/expand_less:" if is_open else ":material/expand_more:",
                  key=f"view_{number}_toggle", on_click=_flip, args=(key,), help="Close or open this section",
                  width="stretch")
    if not is_open:
        return None

    def footer() -> None:
        st.caption(f"Unit: {unit}")
        names = "\n".join(f"- **{SERIES_NAMES.get(s, s)}** ({s})" for s in series)
        lines = "\n".join(f"- {SOURCES[s]}, {PUBLISHER}" for s in sources)
        st.caption(f"Source:\n\n{lines}\n\nSeries:\n\n{names}")
        st.caption("For further information on the series, methods and limitations, please go to the section "
                   "[**Data, methods and limitations**](#data-methods) at the bottom of this page.")
        st.caption(f"{DATE_LABEL}: {latest}")
    return footer


def show_table(frame: pd.DataFrame) -> None:
    """A static table with one decimal place for every number with a fraction."""
    floats = [c for c in frame.columns if pd.api.types.is_float_dtype(frame[c])]
    st.table(frame.style.format({c: "{:.1f}" for c in floats}).hide(axis="index"))


def download(frame: pd.DataFrame, key: str, name: str) -> None:
    st.download_button(DOWNLOAD_LABEL, data=frame.to_csv(index=False).encode("utf-8"),
                       file_name=name, mime="text/csv", key=key)


def fmt_r(value: float) -> str:
    return "n/a" if value is None or (isinstance(value, float) and math.isnan(value)) else f"{value:+.2f}"


def signed(value: float, digits: int = 1) -> str:
    return f"{value:+.{digits}f}"


def chart_layout(fig: go.Figure, height: int, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(height=height, margin={"t": 30, "l": 10, "r": 10, "b": 10}, hovermode="closest",
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
                      plot_bgcolor="white")
    fig.update_xaxes(title_text=x_title, showgrid=True, gridcolor="#ecebe8", zeroline=False)
    fig.update_yaxes(title_text=y_title, showgrid=True, gridcolor="#ecebe8", zeroline=False)
    return style_hover(fig)


def event_label(label: str) -> str:
    """The event name with its dates, for example 'COVID-19 (11 Mar 2020 to 5 May 2023)'."""
    event = an.EVENTS[label]
    start = day_text(event["start"])
    end = day_text(event["end"]) if event["end"] else "continuing"
    return f"{label} ({start} to {end})"


def day_text(iso: str) -> str:
    """A date such as 5 May 2023 (written without platform-specific strftime codes)."""
    day = dt.date.fromisoformat(iso)
    return f"{day.day} {day:%b %Y}"


def timeline_figure(height: int) -> go.Figure:
    """A figure with a narrow event timeline on top and the main chart below, sharing the date axis."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.17, 0.83], vertical_spacing=0.04)
    fig.update_layout(height=height)
    return fig


def add_event_lanes(fig: go.Figure, start: str, end: str, chart_rows: tuple[int, ...] = (2,)) -> None:
    """Draw one lane per event in the top row, clipped to the weeks shown, so overlapping events sit one above the
    other and the overlap reads directly from the chart.  Dotted lines carry the start and end of each event into
    the main chart."""
    lo, hi = pd.Timestamp(start), pd.Timestamp(end)
    for label in reversed(an.EVENT_LABELS):
        event = an.EVENTS[label]
        first = pd.Timestamp(event["start"])
        last = pd.Timestamp(event["end"] or event["last"])
        shown = label.replace(" 2026", "")
        fig.add_trace(go.Scatter(x=[lo, hi], y=[shown, shown], mode="lines", line={"width": 0}, showlegend=False,
                                 hoverinfo="skip"), row=1, col=1)
        if last < lo or first > hi:
            continue
        x0, x1 = max(first, lo), min(last, hi)
        fig.add_trace(go.Scatter(
            x=[x0, x1], y=[shown, shown], mode="lines", line={"color": EVENT_COLOURS[label], "width": 12},
            showlegend=False, name=label,
            hovertemplate=f"<b>{event_label(label)}</b><extra></extra>"), row=1, col=1)
        for edge in (first, pd.Timestamp(event["end"]) if event["end"] else None):
            if edge is not None and lo <= edge <= hi:
                for row in chart_rows:
                    fig.add_vline(x=edge, line_width=1, line_dash="dot", line_color=EVENT_COLOURS[label], row=row,
                                  col=1)
    fig.update_yaxes(row=1, col=1, showgrid=False, tickfont={"size": 11}, fixedrange=True)
    fig.update_xaxes(row=1, col=1, showgrid=False, range=[lo - pd.Timedelta(days=4), hi + pd.Timedelta(days=4)])
    for row in chart_rows:
        fig.update_xaxes(row=row, col=1, range=[lo - pd.Timedelta(days=4), hi + pd.Timedelta(days=4)])



def tick_step(start, end) -> tuple[str, str]:
    """The tick spacing and first tick of a date axis: every six months for long spans (for example 2026/01 and
    2026/07), every three months for one to three years and every month for shorter spans."""
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    step = "M6" if days > 3 * 365 else "M3" if days > 365 else "M1"
    first = pd.Timestamp(start).to_period("M").start_time
    return step, f"{first.year}-01-01"


def time_ticks(fig: go.Figure, start, end, rows: tuple[int, ...] = (2,)) -> None:
    """Label the date axis of the given rows of a figure with subplots, in the form 2026/01."""
    step, tick0 = tick_step(start, end)
    for row in rows:
        fig.update_xaxes(row=row, col=1, dtick=step, tick0=tick0, tickformat="%Y/%m")


# --------------------------------------------------------------------------- #
# Headline metrics (above the views)
# --------------------------------------------------------------------------- #
MEAN_HELP = (
    "How it is calculated: for each product and week of the year (for example week 39), the stock values of the "
    "seven years 2019 to 2025 are added up and divided by seven to give the mean for that week. The difference is "
    "(this week's stock / that mean - 1) x 100. A minus sign means the stock is below its usual level for the same "
    "week of the year. The mean does not change with the dates you select. The tile shows the last week selected."
)
BELOW_HELP = (
    "A week counts as below the range when its stock is lower than the lowest value recorded in the same week of "
    "the year in 2019 to 2025 (the lowest of the seven years, rather than the mean)."
)
ABOVE_HELP = (
    "A week counts as above the range when its stock is higher than the highest value recorded in the same week of "
    "the year in 2019 to 2025 (the highest of the seven years, rather than the mean)."
)


def render_headline(stocks: pd.DataFrame, buffer: pd.DataFrame) -> None:
    latest = latest_observation(buffer)
    spr = buffer.loc[buffer["stock_type"] == "Strategic Petroleum Reserve"].set_index("date")["stock_mbbl"]
    events = an.event_table(buffer).set_index("Event window")
    change_2026 = events.loc["US-Iran conflict 2026", "SPR change"]
    this_year = stocks.loc[stocks["year"] == int(latest[:4])]
    distillate = an.year_summary(this_year.loc[this_year["product"] == "Distillate fuel oil"])
    jet = an.year_summary(this_year.loc[this_year["product"] == "Kerosene-type jet fuel"])
    gasoline = an.year_summary(this_year.loc[this_year["product"] == "Total gasoline"])
    crude = an.year_summary(this_year.loc[this_year["product"] == "Commercial crude oil"])
    st.markdown(f"#### Position in the latest week ({latest})")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Strategic Petroleum Reserve (million barrels)", f"{spr.loc[latest]:.1f}",
              f"{change_2026:+.1f} since the US-Iran conflict began", delta_color="off")
    m2.metric("Distillate fuel oil against the 2019-2025 mean", f"{distillate['latest_deviation']:+.1f}%",
              help=MEAN_HELP)
    m3.metric("Jet fuel against the 2019-2025 mean", f"{jet['latest_deviation']:+.1f}%",
              help=MEAN_HELP)
    m4.metric(f"Distillate weeks below the range in {latest[:4]}", f"{distillate['below']} of {distillate['weeks']}",
              help=BELOW_HELP)
    st.caption(f"The first three tiles give the latest week, and the fourth counts the weeks of {latest[:4]} so far. Distillate fuel oil stocks stood at "
               f"{distillate['latest_stock']:.1f} million barrels and kerosene-type jet fuel stocks at "
               f"{jet['latest_stock']:.1f} million barrels. The SPR change runs from the week before the window of the "
               "2026 conflict opened (week ending 2026-02-27) to the latest week.")
    d_price = price_stats(stocks.loc[stocks["product"] == "Distillate fuel oil"], "brent_usd_bbl")
    j_price = price_stats(stocks.loc[stocks["product"] == "Kerosene-type jet fuel"], "brent_usd_bbl")

    def side(value: float) -> str:
        return f"{abs(value):.1f}% {'below' if value < 0 else 'above'}"

    st.markdown(
        f"**What this means for the two decisions:** Whether to buy forward, hold stocks or rely on suppliers depends "
        f"on how thin the buffer is now. In the latest week distillate fuel oil stood {side(distillate['latest_deviation'])} "
        f"its 2019-2025 mean, jet fuel stood {side(jet['latest_deviation'])} it, and the SPR held {spr.loc[latest]:.1f} "
        f"million barrels, {'down' if change_2026 < 0 else 'up'} {abs(change_2026):.1f} since the US-Iran conflict began. "
        f"Total gasoline stood {side(gasoline['latest_deviation'])} its mean "
        f"({gasoline['latest_position'][0].lower() + gasoline['latest_position'][1:]}), and commercial crude oil "
        f"{side(crude['latest_deviation'])} its mean ({crude['latest_position'][0].lower() + crude['latest_position'][1:]}). "
        f"Comparing pricing risk across periods "
        f"depends on how closely price and stocks moved together. Across all weeks since 2019 the weekly Brent price "
        f"averaged {money(d_price['low'], True)} when distillate stocks lay below their mean and "
        f"{money(d_price['high'], True)} when they lay at or above it (rank correlation {fmt_r(d_price['r'])}, "
        f"{an.strength(d_price['r']).lower()}), against {money(j_price['low'], True)} and {money(j_price['high'], True)} "
        f"for jet fuel ({fmt_r(j_price['r'])}, {an.strength(j_price['r']).lower()}). These are associations in time and "
        "describe the past, and the stock and price view shows how they differ between events.")


# --------------------------------------------------------------------------- #
# View 1: fuel stocks against the 2019-2025 range
# --------------------------------------------------------------------------- #
ALL_YEARS = "All weeks (2019-2026)"
OTHER_WEEKS = "Other weeks (set by the dates or the event periods)"
YEAR_OPTIONS = [ALL_YEARS, *[str(y) for y in YEARS], OTHER_WEEKS]
FIRST_DAY = dt.date(2019, 1, 1)
YEAR_CONTEXT = {
    2019: "the year before COVID-19",
    2020: "the first year of COVID-19, when demand collapsed and stocks built up",
    2021: "the second year of COVID-19",
    2022: "the first year of the Russia-Ukraine war, which overlapped with COVID-19",
    2023: "the year in which COVID-19 ended and the Russia-Ukraine war continued",
    2024: "a later year of the Russia-Ukraine war",
    2025: "a later year of the Russia-Ukraine war",
}


EVENT_NOTE = (
    "COVID-19 (to 5 May 2023) and the US-Iran conflict (from 28 February 2026) do not touch, so the two "
    "events cannot be shown as one stretch of weeks. Select the Russia-Ukraine war as well to join them, "
    "or select one event at a time."
)


# Shared by every view that offers the "Year shown / Weeks shown / Event periods" picker (currently views 1, 3 and 4).
# Each view keeps its own session-state keys under its own prefix (for example "v1_dates", "v3_dates"), and the
# on_change callbacks below take that prefix as an argument (bound with Streamlit's widget `args=`) so the same
# picker logic is not duplicated per view.
def _last_day(prefix: str) -> dt.date:
    return st.session_state[f"{prefix}_last_day"]


def _year_span(prefix: str, year: int) -> tuple[dt.date, dt.date]:
    return max(FIRST_DAY, dt.date(year, 1, 1)), min(_last_day(prefix), dt.date(year, 12, 31))


def _year_label(prefix: str, dates) -> str:
    """The option of 'Year shown' that matches a pair of dates."""
    if len(dates) != 2:
        return OTHER_WEEKS
    if tuple(dates) == (FIRST_DAY, _last_day(prefix)):
        return ALL_YEARS
    for year in YEARS:
        if tuple(dates) == _year_span(prefix, year):
            return str(year)
    return OTHER_WEEKS


def _on_year(prefix: str) -> None:
    choice = st.session_state[f"{prefix}_year"]
    if choice == ALL_YEARS:
        st.session_state[f"{prefix}_dates"] = (FIRST_DAY, _last_day(prefix))
    elif choice != OTHER_WEEKS:
        st.session_state[f"{prefix}_dates"] = _year_span(prefix, int(choice))
    st.session_state[f"{prefix}_events"] = []
    st.session_state[f"{prefix}_events_before"] = []
    st.session_state[f"{prefix}_event_note"] = None


def _on_dates(prefix: str) -> None:
    st.session_state[f"{prefix}_year"] = _year_label(prefix, st.session_state[f"{prefix}_dates"])
    st.session_state[f"{prefix}_events"] = []
    st.session_state[f"{prefix}_events_before"] = []
    st.session_state[f"{prefix}_event_note"] = None


def _on_events(prefix: str) -> None:
    chosen = [label for label in an.EVENT_LABELS if label in (st.session_state[f"{prefix}_events"] or [])]
    if not an.continuous(chosen):
        st.session_state[f"{prefix}_events"] = st.session_state.get(f"{prefix}_events_before", [])
        st.session_state[f"{prefix}_event_note"] = EVENT_NOTE
        return
    st.session_state[f"{prefix}_events_before"] = chosen
    st.session_state[f"{prefix}_event_note"] = None
    if chosen:
        start, end = an.span_of(chosen)
        st.session_state[f"{prefix}_dates"] = (dt.date.fromisoformat(start), dt.date.fromisoformat(end))
    else:
        st.session_state[f"{prefix}_dates"] = (FIRST_DAY, _last_day(prefix))
    st.session_state[f"{prefix}_year"] = _year_label(prefix, st.session_state[f"{prefix}_dates"])


def date_range_picker(prefix: str, stocks: pd.DataFrame, products: list[str] | None = None) -> tuple[str, str, str]:
    """Product + Year shown + Weeks shown (dates) + Event periods pills, shared by every view that filters by a
    date range (views 1, 3 and 4). Returns the selected product and the start/end dates (ISO strings) of the weeks."""
    latest = latest_observation(stocks)
    st.session_state[f"{prefix}_last_day"] = dt.date.fromisoformat(latest)
    st.session_state.setdefault(f"{prefix}_dates", (FIRST_DAY, _last_day(prefix)))
    st.session_state.setdefault(f"{prefix}_year", ALL_YEARS)
    st.session_state.setdefault(f"{prefix}_events", [])

    left, middle, right = st.columns([1.1, 1, 1])
    product = left.selectbox("Product", products or PRODUCTS, index=0, key=f"{prefix}_product")
    middle.selectbox("Year shown", YEAR_OPTIONS, key=f"{prefix}_year", on_change=_on_year, args=(prefix,),
                     help="Choose all weeks or one calendar year. The dates next to it follow the choice.")
    dates = right.date_input("Weeks shown (week-ending dates)", key=f"{prefix}_dates", min_value=FIRST_DAY,
                             max_value=_last_day(prefix), format="DD/MM/YYYY", on_change=_on_dates, args=(prefix,),
                             help="Type or pick a start date and an end date, for example 06/07/2025 to 08/07/2026. "
                                  "A week counts when its week-ending Friday lies between the two dates.")
    st.pills("Event periods (click an event to show it, overlapping events can be combined)", an.EVENT_LABELS,
             selection_mode="multi", key=f"{prefix}_events", on_change=_on_events, args=(prefix,),
             format_func=lambda label: event_label(label).replace(" 2026 (", " ("),
             help="Click an event to show its weeks. Events that overlap or touch can be combined. COVID-19 and the "
                  "US-Iran conflict can only be combined together with the Russia-Ukraine war.")
    if st.session_state.get(f"{prefix}_event_note"):
        st.warning(st.session_state[f"{prefix}_event_note"])

    dates = tuple(dates) if isinstance(dates, (list, tuple)) else (dates,)
    if len(dates) == 1:
        st.caption("Choose an end date as well. Until then the weeks run to the latest week.")
        dates = (dates[0], _last_day(prefix))
    return product, dates[0].isoformat(), dates[1].isoformat()


def band_chart(frame: pd.DataFrame, product: str, start: str, end: str, years: pd.DataFrame) -> go.Figure:
    frame = frame.sort_values("date").merge(years, on="week_of_year", how="left")
    dates = pd.to_datetime(frame["date"])
    fig = timeline_figure(540)
    fig.add_trace(go.Scatter(
        x=dates, y=frame["ref_max_mbbl"], mode="lines", line={"width": 0.6, "color": "#b9b8b3"}, showlegend=False,
        name="Top of the band", customdata=np.stack([frame["high_year"]], axis=-1),
        hovertemplate="Top of the band: %{y:.1f} million barrels, set by %{customdata[0]}<extra></extra>"), row=2, col=1)
    fig.add_trace(go.Scatter(
        x=dates, y=frame["ref_min_mbbl"], mode="lines", line={"width": 0.6, "color": "#b9b8b3"}, fill="tonexty",
        fillcolor=BAND_COLOUR, name="2019-2025 range for the same week (lowest to highest)",
        customdata=np.stack([frame["low_year"]], axis=-1),
        hovertemplate="Bottom of the band: %{y:.1f} million barrels, set by %{customdata[0]}<extra></extra>"),
        row=2, col=1)
    fig.add_trace(go.Scatter(x=dates, y=frame["ref_mean_mbbl"], mode="lines", name="2019-2025 mean for the same week",
                             line={"color": MEAN_COLOUR, "dash": "dash", "width": 1.2}, hoverinfo="skip"), row=2, col=1)
    # The hover text is built here rather than with %{customdata:.1f}: mixing dates and numbers in one customdata
    # array turns the numbers into text, and Plotly then shows them unrounded (for example -12.340076939%).
    hover = [
        f"<b>Week ending {row.date}</b>{GAP}"
        f"Stock: {row.stock_mbbl:.1f} million barrels<br>"
        f"2019-2025 mean for this week: {row.ref_mean_mbbl:.1f} million barrels<br>"
        f"Difference from the mean: {pct(row.deviation_pct)}{GAP}"
        f"2019-2025 range: {row.ref_min_mbbl:.1f} to {row.ref_max_mbbl:.1f} million barrels<br>"
        f"{row.position}{GAP}"
        f"Period: {row.period}"
        for row in frame.itertuples()]
    fig.add_trace(go.Scatter(
        x=dates, y=frame["stock_mbbl"], mode="lines+markers" if len(frame) <= 60 else "lines", name="Stock",
        line={"color": LINE_COLOUR, "width": 2.2}, marker={"size": 5}, text=hover,
        hovertemplate="%{text}<extra></extra>"), row=2, col=1)
    # The trace stays in the figure even without a week below the range, so the traces keep the same order from
    # one selection to the next and the browser never redraws old markers at new positions.
    below = frame.loc[frame["position"] == POSITIONS[0]]
    fig.add_trace(go.Scatter(x=pd.to_datetime(below["date"]), y=below["stock_mbbl"], mode="markers",
                             name="Week below the 2019-2025 range", hoverinfo="skip", showlegend=not below.empty,
                             marker={"color": "#d03b3b", "size": 7, "symbol": "triangle-down",
                                     "line": {"color": "white", "width": 1}}), row=2, col=1)
    add_event_lanes(fig, start, end)
    # Which reference years set the top and bottom of the band is not labelled on the chart itself: with a narrow
    # band the text would sit on top of the line. It is given instead in "Which years set the grey band" below,
    # together with the hover text of the band and the year-count table.
    # The latest week's value is not labelled on the chart itself: with the weeks running close to the right edge,
    # a label there would sit on top of the line. It is shown instead in the metric tiles above the chart and in
    # the hover text of the last point.
    fig.update_layout(margin={"t": 30, "l": 10, "r": 10, "b": 10}, hovermode="closest", plot_bgcolor="white",
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0})
    fig.update_xaxes(row=2, col=1, title_text="Week ending (Friday)", showgrid=True, gridcolor="#ecebe8", type="date")
    fig.update_yaxes(row=2, col=1, title_text=f"{product} stocks (million barrels)", showgrid=True,
                     gridcolor="#ecebe8", zeroline=False)
    style_hover(fig)
    span = frame["ref_max_mbbl"].max() - frame["ref_min_mbbl"].min()
    fig.update_yaxes(row=2, col=1, range=[frame[["ref_min_mbbl", "stock_mbbl"]].min().min() - 0.12 * span,
                                          frame[["ref_max_mbbl", "stock_mbbl"]].max().max() + 0.12 * span])
    time_ticks(fig, start, end)
    return fig


def render_stock_range(stocks: pd.DataFrame) -> None:
    footer = view_header(1, list(PRODUCT_SERIES), ["eia_wstk", "eia_spot"], latest_observation(stocks))
    if footer is None:
        return
    product, start, end = date_range_picker("v1", stocks)
    filtered = stocks.loc[(stocks["product"] == product) & stocks["date"].between(start, end)]

    if filtered.empty:
        st.info("No weeks lie between the selected dates. Choose a wider range of dates.")
    else:
        s = an.year_summary(filtered)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"Stock, week ending {s['latest_date']} (million barrels)", f"{s['latest_stock']:.1f}")
        m2.metric("Difference from the 2019-2025 mean", f"{s['latest_deviation']:+.1f}%", help=MEAN_HELP)
        m3.metric("Weeks below the 2019-2025 range", f"{s['below']} of {s['weeks']}", help=BELOW_HELP)
        m4.metric("Weeks above the 2019-2025 range", f"{s['above']} of {s['weeks']}", help=ABOVE_HELP)
        years = cached_band_years(stocks, product)
        st.plotly_chart(band_chart(filtered, product, start, end, years), key="v1_chart")
        note_list("How to read this chart", [
            "**Blue line:** the weekly stock in million barrels (vertical axis) by week-ending Friday (horizontal "
            "axis). The first tile and the hover text of the last point give the latest week.",
            "**Grey band:** the lowest to the highest stock of the same week of the year in 2019 to 2025. Inside the "
            "band, the stock lies within the experience of those seven years. Because the edges are set week by "
            "week of the year rather than as one flat number, the band rises and falls with the season and repeats "
            "a similar shape each year.",
            "**Dashed line:** the 2019-2025 mean for the same week, the base of the % difference. Like the band, it "
            "is a week-of-year average, so it follows the same seasonal up-and-down pattern each year rather than "
            "running flat.",
            "**Red triangle:** a week below the band, lower than in any of the seven years at that time of the year.",
            "**Top strip:** when each event ran, one lane each. COVID-19 and the Russia-Ukraine war overlap from "
            "24 February 2022 to 5 May 2023. The Russia-Ukraine war and the US-Iran conflict overlap from 28 February "
            "2026. Dotted lines carry the start and end of each event into the chart.",
            "**Hover:** the line gives the exact values of a week. Choose a year, type two dates or click event "
            "periods to change the weeks. The metrics, tables and CSV download follow the same weeks.",
        ])
        position = str(s["latest_position"]).replace("2019-2025 ", "").lower()
        st.info(f"**In this selection:** in the week ending {s['latest_date']}, {product.lower()} stocks stood at "
                f"{s['latest_stock']:.1f} million barrels, {abs(s['latest_deviation']):.{PCT_DIGITS}f}% "
                f"{'below' if s['latest_deviation'] < 0 else 'above'} the 2019-2025 mean for that week and "
                f"{position}. Of the {s['weeks']} weeks shown, {s['below']} lay below the range and {s['above']} "
                "above it.")
        st.markdown("#### Reading the position of the stock")
        st.markdown(
            """
The chart follows the stock week by week and compares each week with the stocks of the same week of the year in 2019
to 2025. A comparison by week of the year removes the normal seasonal pattern, because distillate stocks usually fall
in winter and gasoline stocks usually fall in summer, so a low value only counts as unusual when it lies low for the
time of the year. The reference years include the COVID-19 surplus of 2020 and the low stocks after the start of the
Russia-Ukraine war in 2022, so the band is wide, and a value below the band is lower than in any of those seven years
at the same time of the year.
"""
        )
        st.markdown("**Latest position and weeks outside the range by product:** all five products in the latest week "
                    "of the selected dates, with the number of weeks below and above the range within those dates.")
        show_table(cached_overview(stocks, start, end))
        st.markdown("#### Which years set the grey band")
        top, bottom = years["high_year"].value_counts(), years["low_year"].value_counts()
        st.markdown(
            f"""
The grey band is the record of seven years, so its edges come from particular years. For
{product.lower()}, the top of the band comes mainly from {top.index[0]} ({top.iloc[0]} of 52 weeks,
{YEAR_CONTEXT[top.index[0]]}), and the bottom of the band comes mainly from {bottom.index[0]} ({bottom.iloc[0]} of 52
weeks, {YEAR_CONTEXT[bottom.index[0]]}). The hover text of the band names the year for each week. A stock near the top
of the band is therefore as high as in {top.index[0]}, and a stock near the bottom is as low as in {bottom.index[0]}.
"""
        )
        st.markdown("**Weeks each year sets an edge of the band:** the number of weeks in which each reference year "
                    "gives the top or the bottom of the grey band.")
        show_table(an.band_year_counts(years))
        if filtered["year"].min() <= 2025:
            st.caption("Weeks of 2019 to 2025 belong to the reference years, so their own values helped to set the "
                       "band, and a value at the edge of the band marks the highest or lowest of those years rather "
                       "than an unusual week.")
        st.markdown(
            """
**Limitation:**

- **Stock levels without demand:** The data hold stock levels only, so the chart leaves out how many days of use a
  stock covers, and a low stock may reflect low demand as well as a shortage.
- **Short reference period:** The band rests on seven years that include two shocks, so a value inside the band is
  consistent with a normal market without proving it.
- **Event dates:** The event periods mark the dates of the announcements and reports cited in the section What does
  this question mean?, and a market can react before the first date or after the last date.
- **National totals:** The national stock hides large gaps between regions, which the two regional views show for
  distillate fuel oil and jet fuel.
- **Survey estimates:** The weekly figures are estimates from EIA surveys, which EIA later revises in its monthly
  data, so a single week deserves caution.
- **Distillate and jet fuel as separate products:** Distillate fuel oil covers diesel fuel and heating oil, while
  airlines use kerosene-type jet fuel, which the product selection shows separately.
"""
        )
        records_table(filtered, "v1_records")
    footer()
    download(filtered, "v1_download", "fuel_stocks_filtered.csv")


# --------------------------------------------------------------------------- #
# View 2: commercial crude oil and the Strategic Petroleum Reserve
# --------------------------------------------------------------------------- #
def buffer_chart(frame: pd.DataFrame) -> go.Figure:
    wide = frame.pivot(index="date", columns="stock_type", values="stock_mbbl").sort_index()
    total = wide.sum(axis=1)
    fig = timeline_figure(500)
    for stock_type in ("Commercial crude oil", "Strategic Petroleum Reserve"):
        if stock_type not in wide:
            continue
        values = wide[stock_type]
        hover = [f"<b>{stock_type}</b><br>Week ending {day}{GAP}"
                 f"{value:.1f} million barrels<br>"
                 f"Share of total crude oil stocks: {value / whole * 100:.{PCT_DIGITS}f}%{GAP}"
                 f"Total crude oil stocks: {whole:.1f} million barrels"
                 for day, value, whole in zip(wide.index, values, total)]
        fig.add_trace(go.Scatter(
            x=pd.to_datetime(wide.index), y=values, name=stock_type, mode="lines", stackgroup="crude",
            line={"color": BUFFER_COLOURS[stock_type], "width": 1.5}, text=hover,
            hovertemplate="%{text}<extra></extra>"), row=2, col=1)
    # The lowest SPR week is not labelled on the chart itself, to avoid a box sitting on top of the stacked areas;
    # it is given instead in the "In this selection" note below the chart, together with the hover text.
    add_event_lanes(fig, wide.index.min(), wide.index.max())
    fig.update_layout(margin={"t": 30, "l": 10, "r": 10, "b": 10}, hovermode="closest", plot_bgcolor="white",
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0})
    fig.update_xaxes(row=2, col=1, title_text="Week ending (Friday)", showgrid=True, gridcolor="#ecebe8", type="date")
    fig.update_yaxes(row=2, col=1, title_text="Crude oil stocks (million barrels)", showgrid=True, gridcolor="#ecebe8",
                     zeroline=False)
    time_ticks(fig, wide.index.min(), wide.index.max())
    return style_hover(fig)


def _v2_bounds() -> tuple[dt.date, dt.date]:
    return st.session_state["v2_first_day"], st.session_state["v2_last_day"]


def _on_v2_dates() -> None:
    st.session_state["v2_events"] = []
    st.session_state["v2_events_before"] = []
    st.session_state["v2_event_note"] = None


def _on_v2_events() -> None:
    chosen = [label for label in an.EVENT_LABELS if label in (st.session_state["v2_events"] or [])]
    if not an.continuous(chosen):
        st.session_state["v2_events"] = st.session_state.get("v2_events_before", [])
        st.session_state["v2_event_note"] = (
            "COVID-19 (to 5 May 2023) and the US-Iran conflict (from 28 February 2026) do not touch, so the two "
            "events cannot be shown as one stretch of weeks. Select the Russia-Ukraine war as well to join them, "
            "or select one event at a time.")
        return
    st.session_state["v2_events_before"] = chosen
    st.session_state["v2_event_note"] = None
    first_day, last_day = _v2_bounds()
    if chosen:
        start, end = an.span_of(chosen)
        st.session_state["v2_dates"] = (max(first_day, dt.date.fromisoformat(start)),
                                        min(last_day, dt.date.fromisoformat(end)))
    else:
        st.session_state["v2_dates"] = (first_day, last_day)


def render_crude_buffer(buffer: pd.DataFrame) -> None:
    footer = view_header(2, ["WCESTUS1", "WCSSTUS1"], ["eia_wstk"], latest_observation(buffer))
    if footer is None:
        return
    first = dt.date.fromisoformat(buffer["date"].min())
    last = dt.date.fromisoformat(buffer["date"].max())
    st.session_state["v2_first_day"] = first
    st.session_state["v2_last_day"] = last
    st.session_state.setdefault("v2_dates", (first, last))
    st.session_state.setdefault("v2_events", [])
    dates = st.slider("Weeks shown", min_value=first, max_value=last, step=dt.timedelta(days=7),
                      format="YYYY-MM-DD", key="v2_dates", on_change=_on_v2_dates)
    st.pills("Event periods (click an event to show it, overlapping events can be combined)", an.EVENT_LABELS,
             selection_mode="multi", key="v2_events", on_change=_on_v2_events,
             format_func=lambda label: event_label(label).replace(" 2026 (", " ("),
             help="Click an event to show its weeks. Events that overlap or touch can be combined. COVID-19 and the "
                  "US-Iran conflict can only be combined together with the Russia-Ukraine war.")
    if st.session_state.get("v2_event_note"):
        st.warning(st.session_state["v2_event_note"])
    filtered = buffer.loc[buffer["date"].between(dates[0].isoformat(), dates[1].isoformat())]

    if filtered.empty:
        st.info("No weeks lie in the selected range. Widen the range of weeks.")
    else:
        wide = filtered.pivot(index="date", columns="stock_type", values="stock_mbbl").sort_index()
        spr = wide["Strategic Petroleum Reserve"]
        share = spr / wide.sum(axis=1) * 100
        m1, m2, m3 = st.columns(3)
        m1.metric(f"SPR, week ending {spr.index[-1]} (million barrels)", f"{spr.iloc[-1]:.1f}")
        m2.metric("SPR change over the weeks shown (million barrels)", f"{spr.iloc[-1] - spr.iloc[0]:+.1f}")
        m3.metric("SPR share of total crude oil stocks", f"{share.iloc[-1]:.1f}%",
                  f"{share.iloc[-1] - share.iloc[0]:+.1f}% over the weeks shown", delta_color="off")
        st.plotly_chart(buffer_chart(filtered), key="v2_chart")
        note_list("How to read this chart", [
            "**Areas:** the lower blue area is crude oil that companies hold (commercial stocks), and the upper orange "
            "area is the Strategic Petroleum Reserve (SPR) that the United States government holds, and the top edge of "
            "the stack is their total.",
            "**Tiles:** the SPR change is the SPR in the last week of the weeks shown minus the SPR in the first "
            "week. The SPR share is the SPR divided by the SPR plus commercial crude oil, in the last week shown. "
            "Both depend on the weeks selected, so the same event can show a different change depending on where "
            "the range starts.",
            "**Top strip:** when each event ran, one lane each. Dotted lines carry the start and end of an event "
            "into the chart below. When two events overlap, their lanes show two colour bars at once, one above "
            "the other.",
            "**Hover:** for the stock, its share of the total and the total in each week. Move the slider or click "
            "event periods to change the weeks. The metrics and the CSV download follow the same weeks.",
        ])
        spr_low = spr.idxmin()
        st.info(f"**In this selection:** the SPR moved from {spr.iloc[0]:.1f} to {spr.iloc[-1]:.1f} million barrels "
                f"({spr.iloc[-1] - spr.iloc[0]:+.1f}) between the weeks ending {spr.index[0]} and {spr.index[-1]}, "
                f"and its share of total crude oil stocks went from {share.iloc[0]:.{PCT_DIGITS}f}% to "
                f"{share.iloc[-1]:.{PCT_DIGITS}f}%. The lowest SPR in the weeks shown was {spr.loc[spr_low]:.1f} "
                f"million barrels, in the week ending {spr_low}.")
        events = cached_events(buffer).set_index("Event window")
        phases = cached_phases(buffer).set_index("Period")
        change = phases["SPR change"]
        largest = phases["Largest weekly SPR fall"]
        both_war_covid = "COVID-19 and Russia-Ukraine war"
        both_wars = "Russia-Ukraine war and US-Iran conflict"
        spr_all = buffer.loc[buffer["stock_type"] == "Strategic Petroleum Reserve"].set_index("date")["stock_mbbl"]
        window_2026 = spr_all.loc[an.EVENTS["US-Iran conflict 2026"]["first"]:]
        first_fall = window_2026.diff().lt(-0.1).idxmax()
        largest_phrase = (
            "is the largest weekly fall of any period shown."
            if largest[both_wars] > largest.drop(both_wars).max()
            else f"does not exceed the largest weekly fall of an earlier period "
                 f"({largest.drop(both_wars).max():.1f} million barrels)."
        )
        st.markdown("#### Reading the use of the reserve")
        st.markdown(
            f"""
The reserve fell most while COVID-19 and the Russia-Ukraine war overlapped ({change[both_war_covid]:+.1f} million
barrels from 2022-02-25 to 2023-05-05), rose by {change["Russia-Ukraine war"]:.1f} million barrels in the following
years of the war alone, and fell again by {abs(change[both_wars]):.1f} million barrels after the US-Iran conflict
began. In that last period the reserve first fell by more than 0.1 million barrels in the week ending {first_fall},
and its largest weekly fall ({largest[both_wars]:.1f} million barrels) {largest_phrase}
"""
        )
        st.markdown("**Reserve change by period:** non-overlapping periods across every week from 2019 to the latest "
                    "week, each named after the events under way, with changes that add up to the change over that "
                    "whole span. The weeks selected above leave this table and the next one unchanged.")
        show_table(phases.reset_index().rename(
            columns=lambda c: c if c in ("Period", "Weeks") else f"{c} (million barrels)"))
        events = events.reset_index()
        st.markdown("**Reserve change by event window:** the change from the week before each window opened to its "
                    "last week, with overlapping windows that share weeks, so each event window stands on its own "
                    "and the three changes overlap.")
        show_table(events.rename(columns=lambda c: c if c in ("Event window", "Weeks") else f"{c} (million barrels)"))
        note_list("Background from published reports (outside the measured data)", [
            "**2022 release:** the Biden administration ordered the release of 180 million barrels from the SPR "
            "([Bipartisan Policy Center, 2026](https://bipartisanpolicy.org/explainer/how-the-u-s-strategic-petroleum-reserve-works/)).",
            "**2024 refill price limit:** in March 2024 the Department of Energy set a price of \\$79 per barrel or "
            "below for buying oil to refill the SPR "
            "([DOE, 2024](https://www.energy.gov/ceser/articles/us-department-energy-announces-two-solicitations-purchase-oil-strategic-petroleum)), "
            "and in April 2024 it cancelled two purchases of 3 million barrels in total because of high prices "
            "([E&E News, 2024](https://www.eenews.net/articles/doe-cancels-purchases-for-strategic-oil-reserve/)).",
            "**2026 release:** the United States first tapped the SPR in early March 2026 after the first strikes on "
            "Iran, in coordination with the International Energy Agency "
            "([Al Jazeera, 2026](https://www.aljazeera.com/economy/2026/7/9/why-the-us-strategic-petroleum-reserve-matters-amid-us-iran-tensions)).",
        ])
        st.markdown(
            """
**Limitation:**

- **Crude oil only:** The reserve holds crude oil, so a buyer of diesel fuel or jet fuel still depends on
  refineries to turn released crude oil into products.
- **Policy decisions:** Releases and purchases follow decisions of the government, so a fall in the reserve carries a
  weaker market signal than a fall in commercial stocks.
- **Net weekly change:** The weekly series shows the net change of the reserve, so it cannot separate sales,
  exchanges and returns of crude oil, which EIA reports outside this series.
- **Description of each window:** The tables show what happened during each event window, and the event as a cause
  needs further evidence. A
  fall can follow a decision made before the window opened, or continue a release planned independently of the event.
- **Weeks chosen:** The three tiles and the chart run from the first to the last week shown, so widening or
  narrowing the dates, or choosing an event, changes them. The two tables and the reading of the reserve cover every
  week from 2019 to the latest week.
"""
        )
        records_table(filtered, "v2_records")
    footer()
    download(filtered, "v2_download", "crude_buffer_filtered.csv")


# --------------------------------------------------------------------------- #
# View 3: stock position and the Brent crude oil price
# --------------------------------------------------------------------------- #
def scatter_chart(frame: pd.DataFrame, product: str) -> go.Figure:
    """One point per week against the Brent price, with a second trend line for the WTI price."""
    fig = go.Figure()
    for label in an.GROUP_ORDER:
        part = frame.loc[frame["group"] == label]
        if part.empty:
            continue
        hover = [f"<b>Week ending {row.date}</b><br>Events under way: "
                 f"{' and '.join(an.events_under_way(row.date)) or 'none (before COVID-19)'}{GAP}"
                 f"Stock: {row.stock_mbbl:.1f} million barrels<br>"
                 f"Difference from the 2019-2025 mean: {pct(row.deviation_pct)}{GAP}"
                 f"Mean Brent price: ${row.brent_usd_bbl:.2f} per barrel<br>"
                 f"Mean WTI price: ${row.wti_usd_bbl:.2f} per barrel<br>"
                 f"Brent minus WTI: ${row.brent_usd_bbl - row.wti_usd_bbl:.2f} per barrel"
                 for row in part.itertuples()]
        fig.add_trace(go.Scatter(
            x=part["deviation_pct"], y=part["brent_usd_bbl"], mode="markers", name=label,
            marker={"color": GROUP_COLOURS[label], "size": 8, "opacity": 0.85, "line": {"color": "white", "width": 1}},
            text=hover, hovertemplate="%{text}<extra></extra>"))
    if len(frame) >= 3:
        xs = np.array([frame["deviation_pct"].min(), frame["deviation_pct"].max()])
        for name, column, style in (("Brent", "brent_usd_bbl", {"dash": "dash", "color": "#52514e", "width": 1.5}),
                                    ("WTI", "wti_usd_bbl", {"dash": "dot", "color": "#1f6f8b", "width": 2.2})):
            slope, intercept = np.polyfit(frame["deviation_pct"], frame[column], 1)
            r, _ = an.spearman(frame["deviation_pct"], frame[column])
            fig.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines",
                                     name=f"{name} linear trend (Spearman r = {fmt_r(r)})",
                                     line=style, hoverinfo="skip"))
    # The median Brent price is marked with a dotted line only; its value is not labelled on the chart, to avoid a
    # box sitting on top of the points, and is given instead in the "In this selection" note below the chart.
    median = frame["brent_usd_bbl"].median()
    fig.add_vline(x=0, line_width=1, line_color="#c3c2b7")
    fig.add_hline(y=median, line_width=1, line_dash="dot", line_color="#c3c2b7")
    # Corner labels name the two quadrants that matter for a fuel buyer; they are drawn only when points lie on
    # that side of the vertical line.
    label_style = {"showarrow": False, "font": {"size": 11, "color": "#6b6a66"}, "bgcolor": "rgba(255,255,255,0.85)",
                   "xref": "x domain", "yref": "y domain", "borderpad": 3}
    if frame["deviation_pct"].min() < 0:
        fig.add_annotation(x=0.01, y=0.99, xanchor="left", yanchor="top", align="left",
                           text="<b>Stock below its mean,<br>price above the median</b>", **label_style)
    if frame["deviation_pct"].max() > 0:
        fig.add_annotation(x=0.99, y=0.01, xanchor="right", yanchor="bottom", align="right",
                           text="<b>Stock above its mean,<br>price below the median</b>", **label_style)
    return chart_layout(fig, 520, f"{product} stocks: difference from the 2019-2025 mean for the same week (%)",
                        "Weekly mean spot price ($ per barrel)")


def price_stats(frame: pd.DataFrame, column: str) -> dict:
    """Rank correlation, number of weeks and mean prices below and at or above the stock mean for one price."""
    r, n = an.spearman(frame["deviation_pct"], frame[column])
    low = frame.loc[frame["deviation_pct"] < 0, column]
    high = frame.loc[frame["deviation_pct"] >= 0, column]
    return {"r": r, "n": n, "median": frame[column].median(),
            "low": None if low.empty else low.mean(), "high": None if high.empty else high.mean()}


def money(value, markdown: bool = False) -> str:
    """A price such as $84.4. In markdown text the dollar sign is escaped, so that two prices in one text are not
    read as a formula."""
    if value is None:
        return "n/a"
    return f"\\${value:.1f}" if markdown else f"${value:.1f}"


def render_stock_price(stocks: pd.DataFrame) -> None:
    footer = view_header(3, [*PRODUCT_SERIES, "RBRTE", "RWTC"], ["eia_wstk", "eia_spot"], latest_observation(stocks))
    if footer is None:
        return
    product, start, end = date_range_picker("v3", stocks)
    filtered = stocks.loc[(stocks["product"] == product) & stocks["date"].between(start, end)]

    if filtered.empty:
        st.info("No weeks lie between the selected dates. Choose a wider range of dates.")
    else:
        clicked = st.session_state.get("v3_events") or []
        # The colour group is added to a copy, so the records table and the CSV download keep the dataset columns.
        grouped = filtered.assign(group=an.week_groups(filtered["date"], clicked))
        brent = price_stats(filtered, "brent_usd_bbl")
        wti = price_stats(filtered, "wti_usd_bbl")
        brent_wti_r, _ = an.spearman(filtered["brent_usd_bbl"], filtered["wti_usd_bbl"])
        gap = (filtered["brent_usd_bbl"] - filtered["wti_usd_bbl"]).mean()
        top = st.columns(4)
        top[0].metric("Weeks plotted", f"{brent['n']}")
        top[1].metric("Spearman correlation with Brent (r)", fmt_r(brent["r"]),
                      help=f"Rank correlation between the stock position and the weekly mean Brent price over "
                           f"{brent['n']} weeks. Strength: {an.strength(brent['r'])}.")
        top[2].metric("Mean Brent price when the stock lay below the mean", money(brent["low"]))
        top[3].metric("Mean Brent price when the stock lay at or above the mean", money(brent["high"]))
        bottom = st.columns(4)
        bottom[0].metric("Mean Brent price minus WTI price ($ per barrel)", f"${gap:.1f}")
        bottom[1].metric("Spearman correlation with WTI (r)", fmt_r(wti["r"]),
                         help=f"Rank correlation between the stock position and the weekly mean WTI price over "
                              f"{wti['n']} weeks. Strength: {an.strength(wti['r'])}.")
        bottom[2].metric("Mean WTI price when the stock lay below the mean", money(wti["low"]))
        bottom[3].metric("Mean WTI price when the stock lay at or above the mean", money(wti["high"]))
        st.plotly_chart(scatter_chart(grouped, product), key="v3_chart")
        note_list("How to read this chart", [
            "**Each point is one week.** Its colour marks the latest event to have begun among the events under way "
            "(grey = before COVID-19). A week from 2022-02-25 to 2023-05-05 is therefore coloured as the "
            "Russia-Ukraine war although COVID-19 is also under way. When event periods are clicked above, only the "
            "clicked events count.",
            "**Horizontal position:** how far the stock lay from its 2019-2025 mean for that week. Left of the solid "
            "vertical line = below the mean.",
            "**Height:** the mean Brent spot price of that week. The dotted horizontal line is the median Brent price "
            "of the weeks shown.",
            f"**Two trend lines:** the dashed grey line follows the Brent price and the dotted blue line follows the "
            f"West Texas Intermediate (WTI) price, the price of crude oil delivered at Cushing, Oklahoma. The lines "
            f"run close together because the two prices moved almost together (Spearman r = {fmt_r(brent_wti_r)}), "
            f"with the Brent price \\${gap:.1f} per barrel above the WTI price on average.",
            "**What to look for:** many points in the upper-left corner (low stock, high price) and the lower-right "
            "corner, and trend lines that fall from left to right, mean that low stocks and high prices tended to "
            "occur in the same weeks.",
            "**Hover:** the week, the events under way, the stock and both prices. The year, dates and event periods "
            "above change the weeks plotted, and the tiles, tables and CSV download follow the same weeks.",
        ])
        st.info(f"**In this selection:** {brent['n']} weeks. Weeks with the stock below its mean had a mean Brent "
                f"price of {money(brent['low'], True)} and a mean WTI price of {money(wti['low'], True)}, against "
                f"{money(brent['high'], True)} and {money(wti['high'], True)} in weeks at or above the mean. The Spearman "
                f"coefficient is {fmt_r(brent['r'])} for Brent ({an.strength(brent['r'])}) and {fmt_r(wti['r'])} for "
                f"WTI ({an.strength(wti['r'])}). These are associations, and a causal link needs further evidence.")
        st.markdown("#### Reading the correlation coefficient")
        st.markdown(
            """
The Spearman coefficient compares the ranks of the stock position (horizontal axis) and the weekly mean price
(vertical axis), once for Brent and once for WTI. It ranges from -1 to +1. The sign gives the direction, and a
negative value means that weeks with a lower stock tended to have a higher price. The absolute value gives the
strength, labelled as follows:
"""
        )
        st.markdown(STRENGTH_TABLE)
        st.markdown("**Mean prices by size of the difference from the mean:** weeks grouped by how far the stock lay "
                    "from its 2019-2025 mean (a minus sign means below the mean and a plus sign means above it).")
        show_table(an.deviation_groups(filtered))
        st.markdown("**Correlation by colour group:** the same comparison inside each group of weeks, which shows "
                    "whether the association holds within a group as well as across the whole window.")
        show_table(an.period_table(grouped, "group", an.GROUP_ORDER))
        st.markdown(
            """
**Limitation:**

- **Association only:** The coefficient shows that stock positions and prices moved together, and supply shocks,
  demand and policy can move both, so the effect of low stocks on the price stays open.
- **Dependent weeks:** Neighbouring weeks depend on each other and both series move slowly over months, so the
  coefficient overstates the strength of a week-by-week link, and the dashboard reports point estimates without a
  confidence interval.
- **Variation between groups of weeks:** The table by colour group shows that the association differs from group
  to group and is positive in some groups, so the pattern across the whole window holds for some groups only.
- **Two prices that move together:** Brent and WTI moved almost together, so the WTI line mostly confirms the Brent
  line and adds little independent evidence.
- **Crude oil prices:** The vertical axis shows crude oil prices, while a fuel buyer pays product
  prices, which can move differently.
- **Weekly mean:** The weekly mean hides single days, such as the negative West Texas Intermediate settlement on
  2020-04-20, and weeks with holidays rest on three or four trading days.
"""
        )
        records_table(filtered, "v3_records")
    footer()
    download(filtered, "v3_download", "stock_position_price_filtered.csv")


# --------------------------------------------------------------------------- #
# View 4: regional distillate and jet fuel stocks
# --------------------------------------------------------------------------- #
def heatmap(frame: pd.DataFrame, product: str) -> go.Figure:
    matrix = an.regional_matrix(frame)
    stocks = frame.pivot(index="region", columns="date", values="stock_mbbl").reindex(matrix.index)[matrix.columns]
    limit = max(30.0, math.ceil(np.nanmax(np.abs(matrix.values)) / 10) * 10)
    # The hover text is built here, as in view 1, so that every percentage is rounded to PCT_DIGITS decimal places
    # whatever the browser does with the numbers.
    text = [[f"<b>{region}</b><br>Week ending {week}{GAP}"
             f"Difference from the 2019-2025 mean: {pct(matrix.loc[region, week])}<br>"
             f"Stock: {stocks.loc[region, week]:.1f} million barrels" for week in matrix.columns]
            for region in matrix.index]
    fig = go.Figure(go.Heatmap(
        z=matrix.values, x=pd.to_datetime(matrix.columns), y=list(matrix.index), colorscale=DIVERGING, zmid=0,
        zmin=-limit, zmax=limit, xgap=1 if len(matrix.columns) <= 60 else 0, ygap=2, text=text,
        colorbar={"title": {"text": "Difference from the<br>2019-2025 mean<br>(%)"}, "ticksuffix": "%"},
        hovertemplate="%{text}<extra></extra>"))
    chart_layout(fig, 140 + 60 * len(matrix.index), "Week ending (Friday)", "")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    step, tick0 = tick_step(matrix.columns.min(), matrix.columns.max())
    fig.update_xaxes(showgrid=False, type="date", dtick=step, tick0=tick0, tickformat="%Y/%m")
    # The lowest region in the latest week is not labelled on the heatmap itself, to avoid a box sitting on top of
    # the cells; it is given instead in the "In this selection" note below the chart, together with the hover text.
    return fig


def barrel_chart(frame: pd.DataFrame, product: str, start: str, end: str) -> go.Figure:
    """An event timeline on top and one panel per region below, in million barrels.  Each panel has its own
    vertical axis, because the regions differ greatly in size.  The grey band is the lowest to highest stock
    recorded in the same week of the year in 2019 to 2025, the dashed line is the mean of those years, the blue line
    is the stock and the red markers are the weeks below the band."""
    regions = [r for r in REGIONS if r in set(frame["region"])]
    count = len(regions)
    fig = make_subplots(rows=count + 1, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                        row_heights=[0.5] + [1.0] * count, subplot_titles=["", *regions])
    few = frame["date"].nunique() <= 60
    for row, region in enumerate(regions, start=2):
        part = frame.loc[frame["region"] == region].sort_values("date")
        dates = pd.to_datetime(part["date"])
        first = row == 2
        fig.add_trace(go.Scatter(x=dates, y=part["ref_max_mbbl"], mode="lines", line={"width": 0}, hoverinfo="skip",
                                 showlegend=False, legendgroup="band"), row=row, col=1)
        fig.add_trace(go.Scatter(x=dates, y=part["ref_min_mbbl"], mode="lines", line={"width": 0}, fill="tonexty",
                                 fillcolor=BAND_COLOUR, hoverinfo="skip", name="2019-2025 range (lowest to highest)",
                                 showlegend=first, legendgroup="band"), row=row, col=1)
        fig.add_trace(go.Scatter(x=dates, y=part["ref_mean_mbbl"], mode="lines",
                                 line={"color": MEAN_COLOUR, "width": 1.5, "dash": "dash"}, hoverinfo="skip",
                                 name="2019-2025 mean", showlegend=first, legendgroup="mean"), row=row, col=1)
        hover = [
            f"<b>{region}</b><br>Week ending {row.date}{GAP}"
            f"Stock: {row.stock_mbbl:.1f} million barrels<br>"
            f"Difference from the 2019-2025 mean: {pct(row.deviation_pct)}{GAP}"
            f"2019-2025 lowest: {row.ref_min_mbbl:.1f} million barrels<br>"
            f"2019-2025 mean: {row.ref_mean_mbbl:.1f} million barrels<br>"
            f"2019-2025 highest: {row.ref_max_mbbl:.1f} million barrels"
            for row in part.itertuples()]
        fig.add_trace(go.Scatter(
            x=dates, y=part["stock_mbbl"], mode="lines+markers" if few else "lines",
            line={"color": LINE_COLOUR, "width": 2.2}, marker={"size": 5, "color": LINE_COLOUR}, name="Stock",
            showlegend=first, legendgroup="stock", text=hover, hovertemplate="%{text}<extra></extra>"),
            row=row, col=1)
        below = part.loc[part["position"] == POSITIONS[0]]
        fig.add_trace(go.Scatter(
            x=pd.to_datetime(below["date"]), y=below["stock_mbbl"], mode="markers",
            marker={"size": 8 if few else 5, "color": "#d03b3b", "line": {"width": 1, "color": "white"}},
            name="Week below the 2019-2025 range", showlegend=first, legendgroup="below", hoverinfo="skip"),
            row=row, col=1)
    rows = tuple(range(2, count + 2))
    add_event_lanes(fig, start, end, chart_rows=rows)
    chart_layout(fig, 170 + 140 * count, "", "")
    fig.update_xaxes(title_text="", type="date", row=1, col=1)
    fig.update_xaxes(title_text="Week ending (Friday)", row=count + 1, col=1)
    fig.update_yaxes(title_text="", row=1, col=1)
    for row in rows:
        fig.update_xaxes(row=row, col=1, type="date")
        fig.update_yaxes(row=row, col=1, title_text="")
    fig.update_xaxes(row=1, col=1, showgrid=False)
    time_ticks(fig, start, end, rows=rows)
    # Every panel carries its own date labels (the axes are linked, but each panel is read on its own).
    for row in rows:
        fig.update_xaxes(row=row, col=1, showticklabels=True, tickfont={"size": 10})
    fig.update_annotations(font={"size": 13, "color": "#24231f"}, xanchor="left", x=0)
    fig.add_annotation(x=-0.055, y=0.45, xref="paper", yref="paper", text=f"{product} stock (million barrels)",
                       textangle=-90, showarrow=False, font={"size": 12, "color": "#6b6a66"})
    fig.update_layout(margin={"t": 60, "l": 60, "r": 10, "b": 10})
    return fig


def regional_selection(regional: pd.DataFrame, prefix: str) -> tuple[str, str, str, pd.DataFrame, pd.DataFrame]:
    """The Product, Year shown, Weeks shown, Event periods and Regions controls of one regional view, with their
    session-state keys under the given prefix, so that views 4.1 and 4.2 are filtered independently.  Returns the
    product, the first and last week, the weeks selected for every region and the weeks selected for the chosen
    regions."""
    product, start, end = date_range_picker(prefix, regional, REGIONAL_PRODUCTS)
    regions = st.multiselect("Regions (PADD)", REGIONS, default=REGIONS, key=f"{prefix}_regions")
    in_weeks = regional.loc[(regional["product"] == product) & regional["date"].between(start, end)]
    return product, start, end, in_weeks, in_weeks.loc[in_weeks["region"].isin(regions)]


def reference_warning(frame: pd.DataFrame, what: str) -> None:
    if int(frame["year"].min()) <= 2025:
        st.warning("The weeks of 2019 to 2025 in this selection belong to the reference years, so their own values "
                   f"helped to set the {what} against which they are measured.")


def render_regional(regional: pd.DataFrame) -> None:
    """View 4.1: the heatmap of the difference from the 2019-2025 mean, in %."""
    series = [s for s in SERIES_NAMES if s.startswith(("WDISTP", "WKJSTP"))]
    footer = view_header(4, series, ["eia_wstk"], latest_observation(regional))
    if footer is None:
        return
    product, start, end, in_weeks, filtered = regional_selection(regional, "v4")

    if in_weeks.empty:
        st.info("No weeks lie between the selected dates. Choose a wider range of dates.")
    elif filtered.empty:
        st.info("No regions match the selection. Select at least one region.")
    else:
        summary = an.regional_summary(filtered)
        latest = filtered.loc[filtered["date"] == filtered["date"].max()]
        lowest = latest.loc[latest["deviation_pct"].idxmin()]
        below_now = int((latest["position"] == POSITIONS[0]).sum())
        m1, m2, m3 = st.columns(3)
        m1.metric("Regions shown", f"{latest['region'].nunique()}")
        m2.metric(f"Regions below the 2019-2025 range in the week ending {latest['date'].iloc[0]}",
                  f"{below_now} of {len(latest)}")
        m3.metric(f"Lowest region against the 2019-2025 mean: {lowest['region']}", f"{lowest['deviation_pct']:+.1f}%",
                  help=MEAN_HELP)
        st.plotly_chart(heatmap(filtered, product), key="v4_chart")
        note_list("How to read this chart", [
            "**Each cell is one region in one week** of the weeks shown. Rows are the five PADD regions and columns "
            "are week-ending Fridays.",
            "**Colour:** how far the regional stock lay from its own 2019-2025 mean for the same week. Red = below the "
            "mean, blue = above, pale grey = close to it. A darker colour means a larger gap (see the scale on the "
            "right).",
            "**What to look for:** a row that stays red for many weeks marks a region whose stocks stayed low for a long "
            "time. A red column across all rows marks a week when every region lay below its mean.",
            "**Hover:** for the region, week, % difference and stock in million barrels. The selections above change "
            "the product, weeks and regions shown. The regional barrel chart below shows the same stocks in million barrels.",
        ])
        st.info(f"**In this selection:** in the week ending {latest['date'].iloc[0]}, {below_now} of {len(latest)} "
                f"regions lay below their 2019-2025 range, and {lowest['region']} was furthest below its mean "
                f"({pct(lowest['deviation_pct'])}, {lowest['stock_mbbl']:.1f} million barrels).")
        reference_warning(filtered, "mean")
        st.markdown("#### Reading the regional pattern")
        st.markdown(
            """
The national stock of a product equals the sum of the five Petroleum Administration for Defense Districts (PADD),
and the pipeline checks that the five regions add up to the national total in every week. The heatmap measures
every region against its own 2019-2025 mean for the same week, so a small region and a large region carry equal
weight in the colours. The regional barrel chart below shows the other side: the same gap in % means many more barrels in a large region
than in a small one.
"""
        )
        st.markdown("**Latest stock and weeks outside the range by region:**")
        show_table(summary)
        st.markdown(
            """
**Limitation:**

- **Large regions:** Each PADD covers several states, so a region with normal stocks can still contain local
  shortages beyond the reach of the data.
- **Small regions:** The Rocky Mountain region (PADD 4) holds small stocks, so a small change in barrels produces a
  large change in %.
- **Regional trade:** Pipelines and ships move fuel between regions, so a low stock in one region may be met from
  another region, and a low stock is a signal to check local supply rather than proof of a shortage.
- **Relative change:** The colours show the gap in %, and the regional barrel chart gives the number of barrels.
  They compare each region with its own history, apart from the needs of the buyers in that region.
"""
        )
        records_table(filtered, "v4_records")
    footer()
    download(filtered, "v4_download", "regional_stocks_filtered.csv")


def render_regional_barrels(regional: pd.DataFrame) -> None:
    """View 4.2: one line panel per region in million barrels, with its own controls."""
    series = [s for s in SERIES_NAMES if s.startswith(("WDISTP", "WKJSTP"))]
    footer = view_header(5, series, ["eia_wstk"], latest_observation(regional))
    if footer is None:
        return
    product, start, end, in_weeks, filtered = regional_selection(regional, "v4b")

    if in_weeks.empty:
        st.info("No weeks lie between the selected dates. Choose a wider range of dates.")
    elif filtered.empty:
        st.info("No regions match the selection. Select at least one region.")
    else:
        table = an.regional_barrel_table(filtered)
        latest = filtered.loc[filtered["date"] == filtered["date"].max()]
        below = filtered.loc[filtered["position"] == POSITIONS[0]].groupby("region").size()
        weeks = filtered["date"].nunique()
        m1, m2, m3 = st.columns(3)
        m1.metric("Regions shown", f"{latest['region'].nunique()}")
        if below.empty:
            m2.metric("Most weeks below the 2019-2025 range", f"0 of {weeks}")
            m3.metric(f"Lowest stock, week ending {latest['date'].iloc[0]} (million barrels)",
                      f"{latest['stock_mbbl'].min():.1f}")
        else:
            worst = below.idxmax()
            row = latest.loc[latest["region"] == worst].iloc[0]
            m2.metric(f"Most weeks below the 2019-2025 range: {worst}", f"{below.max()} of {weeks}")
            m3.metric(f"{worst}, week ending {row['date']} (million barrels)", f"{row['stock_mbbl']:.1f}",
                      f"{row['stock_mbbl'] - row['ref_mean_mbbl']:+.1f} against the 2019-2025 mean",
                      delta_color="off")
        st.plotly_chart(barrel_chart(filtered, product, start, end), key="v4_chart_barrels")
        note_list("How to read this chart", [
            "**One panel per region.** The blue line is the stock in million barrels, the grey band runs from the "
            "lowest to the highest stock recorded in the same week of 2019 to 2025, and the dashed line is the mean of "
            "those years. A red marker is a week below the band. The coloured bars on top show the events, as in "
            "the fuel stock chart.",
            "**What to look for:** a blue line that leaves the band shows how many million barrels the gap amounts to. "
            "A line that stays below the band for many weeks marks a long spell below the 2019-2025 range.",
            "**Vertical axes:** each panel has its own axis because the regions differ greatly in size, so compare the "
            "line with its own band, apart from the height of other panels.",
            "**Hover:** shows the region, week, stock, % difference and the 2019-2025 lowest, mean and highest stock. "
            "The regional heatmap above shows the same gaps in %.",
        ])
        if below.empty:
            note = "no region lay below its 2019-2025 range in any of the weeks shown"
        else:
            gap = row["stock_mbbl"] - row["ref_mean_mbbl"]
            side = "below" if gap < 0 else "above"
            note = (f"{worst} had the most weeks below its 2019-2025 range ({below.max()} of {weeks}), and in the week "
                    f"ending {row['date']} its stock was {abs(gap):.1f} million barrels {side} its mean")
        st.info(f"**In this selection:** {note}.")
        reference_warning(filtered, "mean and the band")
        st.markdown("#### Reading the stocks in barrels")
        st.markdown(
            """
The line chart answers a question that the regional heatmap leaves open: how many barrels are missing. A small region such as
the Rocky Mountain region (PADD 4) holds few barrels, so even a large gap in % means few barrels, while a gap of a few %
in the Gulf Coast (PADD 3) or the East Coast (PADD 1) can mean many million barrels. The grey band also shows
how wide the normal range is, so a line that leaves a wide band is more unusual than one that leaves a narrow band.
"""
        )
        st.markdown("**Stock and gap against the 2019-2025 mean by region:**")
        show_table(table)
        st.markdown(
            """
**Limitation:**

- **Separate vertical axes:** Each panel has its own axis, so the height of one panel is comparable only with its
  own band.
- **Large regions:** Each PADD covers several states, so a region with normal stocks can still contain local
  shortages beyond the reach of the data.
- **Regional trade:** Pipelines and ships move fuel between regions, so a low stock in one region may be met from
  another region, and a low stock is a signal to check local supply rather than proof of a shortage.
- **Own history:** The band is each region's own 2019-2025 history, apart from the needs of the buyers in that
  region.
"""
        )
        records_table(filtered, "v4b_records")
    footer()
    download(filtered, "v4b_download", "regional_stocks_barrels_filtered.csv")
