"""Streamlit views.  Each principal view renders inside ``st.container(key=<view id>)``
with its own title, unit, source attribution, latest-observation date, controls,
outputs and filtered CSV download."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from wdi_src import analysis as an
from wdi_src.data import LAST_YEAR, FIRST_YEAR, REGIONS

SOURCE_TITLE = "World Development Indicators (WDI)"
PUBLISHER = "World Bank"
DOWNLOAD_LABEL = "Download filtered data (CSV)"
DATE_LABEL = "Latest observation"
INCOME_ORDER = ["Low income", "Lower middle income", "Upper middle income", "High income", "Not classified"]
# Distinct colours: red for low income, purple for lower middle income, orange for upper middle income, and light
# green for high income.
INCOME_COLOURS = {"Low income": "#d7191c", "Lower middle income": "#8e44ad", "Upper middle income": "#fd9d1b",
                  "High income": "#a6dc7b", "Not classified": "#9e9e9e"}
VIEW_TITLES = [
    "Earlier energy transition vs AI-era digital growth",
    "AI-era digital trend by energy-transition group",
    "Energy and digital readiness map",
    "Which comes first? Lead-lag check",
]
# Economies that the 110m world outlines cannot draw (too small), shown as round markers at approximate locations.
SMALL_ECONOMIES = {
    "ABW": (12.52, -69.97), "AND": (42.55, 1.60), "ASM": (-14.27, -170.13), "ATG": (17.06, -61.80),
    "BHR": (26.07, 50.56), "BMU": (32.31, -64.75), "BRB": (13.19, -59.54), "COM": (-11.65, 43.33),
    "CPV": (16.00, -24.01), "CUW": (12.17, -68.98), "CYM": (19.31, -81.25), "DMA": (15.41, -61.37),
    "FRO": (62.00, -6.78), "FSM": (6.92, 158.16), "GIB": (36.14, -5.35), "GRD": (12.12, -61.68),
    "GUM": (13.44, 144.79), "HKG": (22.32, 114.17), "IMN": (54.24, -4.55), "KIR": (1.45, 173.03),
    "KNA": (17.36, -62.78), "LCA": (13.91, -60.98), "LIE": (47.17, 9.56), "MAC": (22.20, 113.54),
    "MAF": (18.08, -63.05), "MCO": (43.74, 7.42), "MDV": (3.20, 73.22), "MHL": (7.13, 171.18),
    "MLT": (35.94, 14.38), "MNP": (15.10, 145.67), "MUS": (-20.35, 57.55), "NRU": (-0.52, 166.93),
    "PLW": (7.51, 134.58), "PYF": (-17.68, -149.41), "SGP": (1.35, 103.82), "SMR": (43.94, 12.46),
    "STP": (0.19, 6.61), "SXM": (18.04, -63.07), "SYC": (-4.68, 55.49), "TCA": (21.69, -71.80),
    "TON": (-21.18, -175.20), "TUV": (-7.11, 177.65), "VCT": (13.25, -61.20), "VGB": (18.42, -64.64),
    "VIR": (18.34, -64.90), "WSM": (-13.76, -172.10), "XKX": (42.60, 20.90),
}
# Caribbean markers lie close together, so they are drawn smaller than the other markers.
CROWDED_MARKERS = {"ABW", "ATG", "BRB", "CUW", "CYM", "DMA", "GRD", "KNA", "LCA", "MAF", "SXM", "TCA", "VCT",
                   "VGB", "VIR"}
# One colour for each energy-transition group, used by every chart in view 2.
GROUP_COLOURS = {
    "Cut coal share by 5+ points": "#2a9d8f", "Little change (within 5 points)": "#7a8aa0",
    "Raised coal share by 5+ points": "#e76f51", "No coal power": "#6a4c93", "No coal data": "#b0b0b0",
}
MIN_GROUP = 5  # groups with fewer countries appear in the line chart only
INDICATOR_TITLES = {
    "EG.ELC.COAL.ZS": "Electricity production from coal sources",
    "EG.USE.ELEC.KH.PC": "Electric power consumption",
    "BX.GSR.CCIS.ZS": "ICT service exports",
    "IT.NET.SECR.P6": "Secure Internet servers",
    "IT.NET.USER.ZS": "Individuals using the Internet",
    "NY.GDP.PCAP.PP.KD": "GDP per capita, PPP",
}


# --------------------------------------------------------------------------- #
# Cached derived data
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def cached_change_table(panel: pd.DataFrame, energy: str, digital: str) -> pd.DataFrame:
    return an.change_table(panel, energy, digital)


@st.cache_data(show_spinner=False)
def cached_group_trend(panel: pd.DataFrame, digital: str, start: int, end: int) -> pd.DataFrame:
    return an.group_trend(panel, digital, start, end)


@st.cache_data(show_spinner=False)
def cached_lead_lag(panel: pd.DataFrame, energy: str, control_income: bool) -> pd.DataFrame:
    return an.lead_lag(panel, energy, control_income)


@st.cache_data(show_spinner=False)
def cached_ranks(panel: pd.DataFrame, measure: str, year: int) -> pd.DataFrame:
    return an.readiness_ranks(panel, measure, year)


# --------------------------------------------------------------------------- #
# Shared helpers
# --------------------------------------------------------------------------- #
def latest_observation(panel: pd.DataFrame) -> str:
    return pd.to_datetime(panel["date"]).max().date().isoformat()


def note(label: str, text: str) -> None:
    """A short explanation shown directly below the outputs as plain text."""
    st.markdown(f"**{label}:** {text}")


RECORD_ROWS = 15
ROW_PIXELS = 35


def records_table(frame: pd.DataFrame, key: str) -> None:
    """Show the filtered records (the rows of the CSV download) in a scrollable table with a row number."""
    with st.expander("**Filtered records**"):
        st.caption(f"{len(frame):,} records match the current selection, and the CSV download contains the same rows. "
                   f"The table shows about {RECORD_ROWS} rows at a time, and the scroll bar reveals the rest.")
        shown = frame.reset_index(drop=True)
        shown.index = shown.index + 1
        st.dataframe(shown, hide_index=False, height=ROW_PIXELS * (RECORD_ROWS + 1) + 3, key=key)


def not_plotted(panel: pd.DataFrame, plotted: pd.Series, energy: str, digital: str) -> pd.DataFrame:
    """List the selected economies that the scatter plot leaves out, with the reason for each."""
    e_col, e_method, _ = an.ENERGY_MEASURES[energy]
    d_col, d_method, _ = an.DIGITAL_MEASURES[digital]
    e_start, e_end = an.ENERGY_PERIOD
    d_start, d_end = an.AI_ERA_PERIOD
    energy_wide = panel.pivot(index="country_code", columns="year", values=e_col)
    digital_wide = panel.pivot(index="country_code", columns="year", values=d_col)
    info = panel.sort_values("year").groupby("country_code")[["country", "region", "income_group"]].last()
    rows = []
    for code in info.index.difference(pd.Index(plotted)):
        reasons = []
        first, last = energy_wide.loc[code, e_start], energy_wide.loc[code, e_end]
        gaps = [str(y) for y, value in ((e_start, first), (e_end, last)) if pd.isna(value)]
        if gaps:
            reasons.append(f"{energy} missing for {' and '.join(gaps)}")
        elif e_method == "reduction_pp" and first == 0 and last == 0:
            reasons.append(f"No coal-fired generation in {e_start} and {e_end}")
        elif e_method == "pct" and first <= 0:
            reasons.append(f"Zero electricity use in {e_start}, so no percentage change exists")
        first, last = digital_wide.loc[code, d_start], digital_wide.loc[code, d_end]
        gaps = [str(y) for y, value in ((d_start, first), (d_end, last)) if pd.isna(value)]
        if gaps:
            reasons.append(f"{digital} missing for {' and '.join(gaps)}")
        elif d_method == "log10" and (first <= 0 or last <= 0):
            reasons.append(f"Zero value in {d_start} or {d_end}, so no logarithmic change exists")
        rows.append({"Country": info.loc[code, "country"], "Region": info.loc[code, "region"],
                     "Income group": info.loc[code, "income_group"],
                     "Reason": "; ".join(reasons) or "No comparable change"})
    result = pd.DataFrame(rows, columns=["Country", "Region", "Income group", "Reason"])
    result = result.sort_values("Country").reset_index(drop=True)
    result.index = result.index + 1
    return result


def no_data_table(panel: pd.DataFrame, measure: str, year: int) -> pd.DataFrame:
    """List the economies that report no value for the map indicator in the selected year."""
    column = an.MAP_MEASURES[measure][0]
    info = panel.sort_values("year").groupby("country_code")[["country", "region", "income_group"]].last()
    reported = panel.loc[panel[column].notna(), ["country_code", "year"]]
    in_year = set(reported.loc[reported["year"] == year, "country_code"])
    earlier = reported.loc[reported["year"] < year].groupby("country_code")["year"].max()
    later = reported.loc[reported["year"] > year].groupby("country_code")["year"].min()
    rows = []
    for code in info.index:
        if code in in_year:
            continue
        if code in earlier.index:
            detail = f"Last reported in {int(earlier[code])}"
        elif code in later.index:
            detail = f"First reported in {int(later[code])}"
        else:
            detail = f"No value in {panel['year'].min()}-{panel['year'].max()}"
        rows.append({"Country": info.loc[code, "country"], "Region": info.loc[code, "region"],
                     "Income group": info.loc[code, "income_group"],
                     "Reason": f"No value for {measure} in {year}; {detail[0].lower()}{detail[1:]}"})
    result = pd.DataFrame(rows, columns=["Country", "Region", "Income group", "Reason"])
    result = result.sort_values("Country").reset_index(drop=True)
    result.index = result.index + 1
    return result


def top_summary(ranked: pd.DataFrame) -> tuple[float, int, list[str]]:
    """Return the top percentile, the number of economies that share it and up to five of their names."""
    top = ranked["readiness_percentile"].max()
    leaders = ranked.loc[ranked["readiness_percentile"] == top, "country"].tolist()
    return float(top), len(leaders), leaders[:5]


def region_summary(ranked: pd.DataFrame) -> pd.DataFrame:
    """Median percentile and number of reporting economies for each region, highest median first."""
    grouped = ranked.groupby("region")["readiness_percentile"].agg(median="median", economies="count")
    return grouped.sort_values(["median", "economies"], ascending=False).reset_index()


def ranking_movement(panel: pd.DataFrame, measure: str, start: int, end: int) -> pd.DataFrame:
    """Compare the rank and the percentile of each economy between two years."""
    first = cached_ranks(panel, measure, start).copy()
    last = cached_ranks(panel, measure, end).copy()
    first["rank"] = first["readiness_percentile"].rank(ascending=False, method="min").astype(int)
    last["rank"] = last["readiness_percentile"].rank(ascending=False, method="min").astype(int)
    both = first.merge(last, on="country_code", suffixes=("_a", "_b"))
    result = pd.DataFrame({
        "Country": both["country_a"], "Region": both["region_a"],
        f"Percentile {start}": both["readiness_percentile_a"], f"Percentile {end}": both["readiness_percentile_b"],
        "Change (points)": (both["readiness_percentile_b"] - both["readiness_percentile_a"]).round(1),
        f"Rank {start}": both["rank_a"], f"Rank {end}": both["rank_b"],
        "Places moved": both["rank_a"] - both["rank_b"],
    })
    result["Movement"] = result["Places moved"].map(
        lambda moved: f"Up {moved}" if moved > 0 else (f"Down {-moved}" if moved < 0 else "No change"))
    return result.sort_values(["Change (points)", "Country"], ascending=[False, True]).reset_index(drop=True)


def _flip(key: str) -> None:
    st.session_state[key] = not st.session_state.get(key, True)


def view_header(title: str, unit: str, codes: list[str], latest: str):
    """Draw the view title with an open/close button and return a footer function that draws the unit, the
    source and the latest observation just above the download button. The function returns None when the
    reader has closed the view, and the view then shows its title only."""
    number = VIEW_TITLES.index(title) + 1
    key = f"view_{number}_open"
    st.session_state.setdefault(key, True)
    is_open = st.session_state[key]
    heading, toggle = st.columns([8, 1.2], vertical_alignment="center")
    heading.subheader(f"{number}. {title}", anchor=f"view-{number}")
    toggle.button("Close" if is_open else "Open", icon=":material/expand_less:" if is_open else ":material/expand_more:",
                  key=f"view_{number}_toggle", on_click=_flip, args=(key,), help="Close or open this section",
                  width="stretch")
    if not is_open:
        return None

    def details() -> None:
        st.caption(f"Unit: {unit}")
        indicators = "\n".join(f"- **{INDICATOR_TITLES[code]}** ({code})" for code in codes)
        st.caption(f"Source: {SOURCE_TITLE}, {PUBLISHER}\n\n{indicators}")
        st.caption("For further information on the indicators, methods and limitations, please go to the section "
                   "[**Data, methods and limitations**](#data-methods) at the bottom of this page.")

    def footer() -> None:
        details()
        st.caption(f"{DATE_LABEL}: {latest}")
    return footer


def download(frame: pd.DataFrame, key: str, name: str) -> None:
    st.download_button(DOWNLOAD_LABEL, data=frame.to_csv(index=False).encode("utf-8"),
                       file_name=name, mime="text/csv", key=key)


def map_config() -> dict:
    """Serve world outlines from ./static when static serving is on (the map then draws offline);
    otherwise let Plotly use its default online outlines."""
    try:
        local = bool(st.get_option("server.enableStaticServing"))
    except Exception:
        local = False
    return {"topojsonURL": "app/static/"} if local else {}


def fmt_r(value: float) -> str:
    return "n/a" if value is None or (isinstance(value, float) and math.isnan(value)) else f"{value:+.2f}"


# --------------------------------------------------------------------------- #
# View 1: earlier energy transition vs AI-era digital growth
# --------------------------------------------------------------------------- #
def render_transition_vs_digital(panel: pd.DataFrame) -> None:
    footer = view_header(
        "Earlier energy transition vs AI-era digital growth",
        "% (difference in share), % change or log10 points (shown on each axis)",
        ["EG.ELC.COAL.ZS", "EG.USE.ELEC.KH.PC", "BX.GSR.CCIS.ZS", "IT.NET.SECR.P6",
         "IT.NET.USER.ZS", "NY.GDP.PCAP.PP.KD"],
        latest_observation(panel),
    )
    if footer is None:
        return
    left, middle, right = st.columns([1, 1, 2])
    energy = left.selectbox("Energy measure (2015-2021)", list(an.ENERGY_MEASURES), key="v1_energy")
    digital = middle.selectbox("Digital measure (2021-2024)", list(an.DIGITAL_MEASURES), key="v1_digital")
    regions = right.multiselect("Regions", REGIONS, default=REGIONS, key="v1_regions")

    filtered = panel.loc[panel["region"].isin(regions)]
    if filtered.empty:
        st.info("No countries match the selected regions.")
    else:
        table = cached_change_table(filtered, energy, digital)
        e_unit = an.ENERGY_MEASURES[energy][2]
        d_unit = an.DIGITAL_MEASURES[digital][2]
        r_raw, n = an.spearman(table["energy_change"], table["digital_change"])
        r_ctrl, n_ctrl = an.spearman(table["energy_change"], table["digital_change"], table["log_gdp_start"])
        m1, m2, m3 = st.columns(3)
        m1.metric("Countries plotted", f"{n}")
        m2.metric("Spearman correlation (r)", fmt_r(r_raw),
                  help=f"Rank correlation between the energy change and the digital change; {n} countries")
        m3.metric("r after controlling for income", fmt_r(r_ctrl), help=f"Partial rank correlation; {n_ctrl} countries with GDP data")
        if table.empty:
            st.info("The selected regions have no countries with both endpoint values; choose more regions.")
        fig = px.scatter(
            table, x="energy_change", y="digital_change", color="income_group",
            hover_name="country", custom_data=["region"],
            category_orders={"income_group": INCOME_ORDER},
            color_discrete_map=INCOME_COLOURS,
            labels={"energy_change": f"{energy}, 2015-2021 ({e_unit})",
                    "digital_change": f"{digital}, 2021-2024 ({d_unit})", "income_group": "Income group"},
        )
        fig.update_traces(hovertemplate=(
            "<b>%{hovertext}</b><br>Income group: %{fullData.name}<br>"
            f"{energy}, 2015-2021 ({e_unit}): " "%{x:.2f}<br>"
            f"{digital}, 2021-2024 ({d_unit}): " "%{y:.2f}<br>"
            "Region: %{customdata[0]}<extra></extra>"))
        if len(table) >= 3:
            slope, intercept = np.polyfit(table["energy_change"], table["digital_change"], 1)
            xs = [table["energy_change"].min(), table["energy_change"].max()]
            fig.add_trace(go.Scatter(x=xs, y=[slope * x + intercept for x in xs], mode="lines",
                                     name="Linear trend", line={"dash": "dash", "color": "grey"}))
        fig.add_hline(y=0, line_width=1, line_color="lightgrey")
        fig.add_vline(x=0, line_width=1, line_color="lightgrey")
        fig.update_layout(height=460, margin={"t": 30}, legend_title_text="Income group")
        st.plotly_chart(fig, key="v1_chart")
        st.markdown("#### Reading the correlation coefficients")
        st.markdown(
            """
The chart compares the energy change of each economy over 2015 to 2021 with the digital change of the same economy
over 2021 to 2024, and every point represents one economy. The energy period ends in 2021 because the dataset
contains much incomplete energy information after 2021, where the coal share covers far fewer economies from 2022 and
the electricity use covers far fewer economies in 2024, and the digital period covers 2022 to 2024, the years when
generative-AI tools became widely used.

Both coefficients range from -1 to +1, where the sign gives the direction of the association and the absolute value
gives its strength. A value of +1 means that the economies rank identically on both changes, a value of 0 means
that no association exists, and a value of -1 means that the ranks run in opposite order.

| Absolute value | Strength of association |
|---|---|
| 0.00 to 0.20 | Very weak or none |
| 0.20 to 0.40 | Weak |
| 0.40 to 0.60 | Moderate |
| 0.60 to 0.80 | Strong |
| 0.80 to 1.00 | Very strong |

The first coefficient (Spearman r) measures the direct association between the two changes, and the second
coefficient removes the effect of income first, so the reader can compare the two values as follows.

| Comparison of the two coefficients | Meaning |
|---|---|
| The two values differ by less than 0.1 | Income has little influence on this association |
| The second value is clearly smaller and close to 0 | The association almost disappears after the effect of income is removed |
| The second value has the opposite sign | Income hides the direction of the association, so the reader should interpret it with caution |

These comparisons describe only how income changes the value of r and do not show that income is the cause of any
association, because other factors remain in the result.
"""
        )
        note(
            "How to read this chart",
            "Each point represents one economy and plots the energy change over 2015-2021 (horizontal axis) against "
            "the digital change over 2021-2024 (vertical axis), and the colour of the point marks the income group "
            "of the economy. A positive coefficient means that economies with a larger energy change also recorded "
            "faster digital growth, and a point in the upper right corner marks an economy with both a larger energy "
            "change and faster digital growth. The dashed line is a straight line fitted to the points and gives "
            "only a rough guide, because it reacts to extreme economies more strongly than the rank-based "
            "coefficient does. The hover text shows the economy, the income group, both changes and the region, and "
            "the selection of regions above the chart changes the economies that enter both coefficients.",
        )
        st.markdown(
            """
**Limitation:**

- **No cause can be concluded:** A positive or negative coefficient shows only that the two changes occur together
  across economies, and policy, income, education or investment could drive both changes, so the reader should not
  describe the energy change as the reason for the digital change.
- **Economies left out:** The chart excludes economies with no coal-fired generation in both 2015 and 2021, because
  those economies have no coal share to reduce, and it excludes economies with a missing value at the start or the end
  of a period, and the list under Countries not plotted names each of them.
- **Periods that follow each other:** The energy change ends in 2021 and the digital change starts in 2021, so the chart
  describes a sequence over six and three years and does not describe the response to any single event.
- **A changing sample:** The number of economies differs between selections, and a coefficient based on few economies,
  for example after the choice of one small region, gives a less reliable result.
- **Partial control for income:** The second coefficient removes only the effect of the income rank in 2015 and assumes
  a straight-line relationship, so other factors remain in the result.
- **Rank order:** The coefficient compares the order of the economies, so the size of a change stays outside the
  comparison, because the energy and digital measures use different units.
"""
        )
        records_table(filtered, "v1_records")
        left_out = not_plotted(filtered, table["country_code"], energy, digital)
        with st.expander("**Countries not plotted**"):
            st.caption(f"{len(left_out)} of {filtered['country_code'].nunique()} selected economies do not appear in "
                       "the chart, and the reason for each one is listed below.")
            st.dataframe(left_out, hide_index=False, height=ROW_PIXELS * (RECORD_ROWS + 1) + 3, key="v1_missing",
                         column_config={"Reason": st.column_config.TextColumn("Reason", width=640)})
    footer()
    download(filtered, "v1_download", "transition_vs_digital_filtered.csv")


# --------------------------------------------------------------------------- #
# View 2: AI-era trend by energy-transition group
# --------------------------------------------------------------------------- #
def eligible_groups(trend: pd.DataFrame) -> list[str]:
    """Energy-transition groups with enough countries for the panel and rank charts."""
    counts = trend.groupby("group")["countries"].first()
    return [g for g in an.TRANSITION_GROUPS if g in counts.index and counts[g] >= MIN_GROUP]


FOCUS_COLOURS = {**GROUP_COLOURS, "No coal data": "#d4a017"}  # colour of the group with no coal data when chosen


def trend_order(trend: pd.DataFrame, focus: list[str]) -> list[str]:
    """Draw order of the groups: the chosen groups last, so that their lines lie above the grey lines."""
    groups = [g for g in an.TRANSITION_GROUPS if g in set(trend["group"])]
    return [g for g in groups if g not in focus] + [g for g in groups if g in focus]


def trend_chart(trend: pd.DataFrame, start: int, end: int, digital: str, focus: list[str]) -> go.Figure:
    """Median index of every group in one chart. The chosen groups are coloured and the other groups turn grey."""
    wide = trend.pivot(index="year", columns="group", values="index")
    counts = trend.groupby("group")["countries"].first()
    highlight = bool(focus)
    fig = go.Figure()
    if end >= 2022:
        fig.add_vrect(x0=max(start, 2021.5), x1=end + 0.3, fillcolor="lightblue", opacity=0.25, line_width=0,
                      layer="below", annotation_text="AI era (2022+)", annotation_position="top left")
    for group in trend_order(trend, focus):
        chosen = highlight and group in focus
        if not highlight:
            colour, width, size = GROUP_COLOURS[group], 3, 7
        elif chosen:
            colour, width, size = FOCUS_COLOURS[group], 5, 9
        else:
            colour, width, size = "#cfcfcf", 1.5, 5
        fig.add_trace(go.Scatter(
            x=wide.index, y=wide[group], mode="lines+markers", name=f"{group} ({counts[group]} countries)",
            showlegend=chosen or not highlight,
            customdata=[group] * len(wide), line={"color": colour, "width": width}, marker={"size": size},
            selected={"marker": {"opacity": 1}}, unselected={"marker": {"opacity": 1}},
            hovertemplate=("Energy-transition group: " + group + "<br>Year: %{x}<br>"
                           f"Median index ({start} = 100): " "%{y:.1f}<extra></extra>")))
    fig.add_hline(y=100, line_width=1, line_color="#999999")
    fig.update_xaxes(tickvals=list(wide.index), showgrid=False, title="Year")
    fig.update_yaxes(title=f"{digital}: median index ({start} = 100)", gridcolor="#eeeeee")
    fig.update_layout(
        height=470, plot_bgcolor="white", clickmode="event+select", margin={"t": 30},
        legend={"orientation": "h", "y": -0.25, "itemclick": False, "itemdoubleclick": False,
                "title": {"text": "Colour key (choose groups with the buttons above the chart)"}})
    return fig


def bump_ranks(trend: pd.DataFrame, groups: list[str], start: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the median index and the rank (1 = highest) of every group for each year after the first."""
    wide = trend[trend["group"].isin(groups)].pivot(index="year", columns="group", values="index")[groups]
    ranks = wide.rank(axis=1, ascending=False, method="min").astype(int)
    return wide.loc[start + 1:], ranks.loc[start + 1:]


def bump_chart(values: pd.DataFrame, ranks: pd.DataFrame, counts: pd.Series, start: int, end: int,
               chosen: tuple[int, int] | None) -> go.Figure:
    """Rank of each group by year. The chosen circle (trace, point) grows and shows its median index."""
    fig = go.Figure()
    years = list(ranks.index)
    if end >= 2022:
        fig.add_vrect(x0=max(start + 0.5, 2021.5), x1=end + 0.45, fillcolor="lightblue", opacity=0.25,
                      line_width=0, layer="below", annotation_text="AI era (2022+)", annotation_position="top left")
    for t, group in enumerate(ranks.columns):
        sizes = [24] * len(years)
        labels = [str(r) for r in ranks[group]]
        if chosen and chosen[0] == t and chosen[1] < len(years):
            sizes[chosen[1]] = 46
            labels[chosen[1]] = f"{values[group].iloc[chosen[1]]:.0f}"
        fig.add_trace(go.Scatter(
            x=years, y=ranks[group], mode="lines+markers+text", name=group, showlegend=False,
            text=labels, textposition="middle center", textfont={"color": "white", "size": 12},
            line={"color": GROUP_COLOURS[group], "width": 6}, marker={"size": sizes, "color": GROUP_COLOURS[group]},
            customdata=values[group].round(1),
            selected={"marker": {"opacity": 1}}, unselected={"marker": {"opacity": 1}},
            hovertemplate=("<b>%{fullData.name}</b><br>Year: %{x}<br>Rank: %{y}<br>"
                           f"Median index ({start} = 100): " "%{customdata:.1f}<extra></extra>")))
        fig.add_annotation(x=years[-1], y=ranks[group].iloc[-1], xref="x", yref="y", xanchor="left", xshift=30,
                           showarrow=False, text=f"<b>{group}</b> ({counts[group]})",
                           font={"color": GROUP_COLOURS[group], "size": 12})
    top = len(ranks.columns)
    fig.update_layout(
        height=140 * top + 120, margin={"t": 30, "r": 250, "b": 30}, plot_bgcolor="white", clickmode="event+select",
        yaxis={"autorange": False, "range": [top + 0.6, 0.4], "tickvals": list(range(1, top + 1)),
               "title": "Rank (1 = highest median index)", "gridcolor": "#eeeeee"},
        xaxis={"tickvals": years, "showgrid": False, "range": [start + 0.5, end + 0.45]})
    return fig


def render_ai_era_trends(panel: pd.DataFrame) -> None:
    footer = view_header(
        "AI-era digital trend by energy-transition group",
        "index, first year shown = 100 (median across countries)",
        ["EG.ELC.COAL.ZS", "BX.GSR.CCIS.ZS", "IT.NET.SECR.P6", "IT.NET.USER.ZS"],
        latest_observation(panel),
    )
    if footer is None:
        return
    left, right = st.columns([1, 2])
    digital = left.selectbox("Digital measure", list(an.DIGITAL_MEASURES), key="v2_digital")
    start, end = right.slider("Years shown", FIRST_YEAR, LAST_YEAR, (FIRST_YEAR, LAST_YEAR), key="v2_years")

    filtered = panel.loc[panel["year"].between(start, end)]
    if start == end:
        st.info("Choose at least two years to draw a trend.")
    else:
        trend = cached_group_trend(panel, digital, start, end)
        counts = trend.groupby("group")["countries"].first()
        options = [g for g in an.TRANSITION_GROUPS if g in counts.index]
        st.session_state["v2_focus"] = [g for g in st.session_state.get("v2_focus", []) if g in options]
        order = trend_order(trend, st.session_state["v2_focus"])

        def pick_group() -> None:
            """Add the group of a point clicked in the chart to the highlighted groups, or remove it."""
            clicked = st.session_state.get("v2_chart")
            points = (clicked or {}).get("selection", {}).get("points", []) if isinstance(clicked, dict) else []
            if points:
                data = points[0].get("customdata")
                name = data[0] if isinstance(data, (list, tuple)) and data else data
                if name not in options:
                    index = int(points[0].get("curve_number", -1))
                    name = order[index] if 0 <= index < len(order) else None
                if name in options:
                    chosen = list(st.session_state.get("v2_focus", []))
                    st.session_state["v2_focus"] = [g for g in chosen if g != name] if name in chosen else chosen + [name]

        st.markdown("#### Median index of each group over time")
        st.caption("Each line shows how far the typical economy of a group moved from the first year shown (index 100), "
                   "so a higher line means stronger growth of the selected digital measure.")
        focus = st.pills("Highlight one or more groups (or click lines in the chart)", options,
                         selection_mode="multi", key="v2_focus", format_func=lambda g: f"{g} ({counts[g]})") or []
        all_button, clear_button, _ = st.columns([1, 1, 4])
        all_button.button("Select all groups", key="v2_select_all", use_container_width=True,
                          on_click=lambda: st.session_state.update(v2_focus=list(options)))
        clear_button.button("Clear selection", key="v2_clear", use_container_width=True,
                            on_click=lambda: st.session_state.update(v2_focus=[]))
        st.caption("Without a choice every group appears in colour. A chosen group stays coloured and the other groups "
                   "turn grey, and a second click on a button removes the group again.")
        st.plotly_chart(trend_chart(trend, start, end, digital, focus), key="v2_chart", on_select=pick_group,
                        selection_mode="points")
        st.dataframe(
            an.group_summary(trend, start, end).rename(columns={
                "Energy-transition group (2015-2021)":
                    "Energy-transition group (change in coal share, 2015-2021, in %)"}),
            hide_index=True, key="v2_table")
        groups = eligible_groups(trend)

        st.markdown("#### Reading the median index")
        st.markdown(
            """
The median index describes the typical change of the selected digital measure inside each energy-transition group. The
dashboard divides the economies into groups by the change of the coal share in electricity production between 2015
and 2021, takes the median value of the digital measure across the economies of each group in every year, and sets the
median of the first year shown to 100. A value of 120 therefore means that the typical economy of the group recorded a
value 20 percent above the first year shown, and a value below 100 means a decline. The median limits the influence of
a few extreme economies, but the index describes the group and does not describe any single economy.
"""
        )
        note(
            "How the groups are formed",
            "The dashboard subtracts the coal share of electricity production in 2015 from the coal share in 2021 "
            "for every economy, and the unit of this difference is the % of electricity production, so the value "
            "describes the gap between two shares. An economy with a coal share of 40% in 2015 and 35% in 2021 "
            "changed by minus 5% and belongs to the group that cut the coal share by 5 points or more, an economy "
            "that moved from 40% to 38% changed by minus 2% and belongs to the group with little "
            "change, and an economy that moved from 20% to 28% changed by plus 8% and belongs to "
            "the group that raised the coal share by 5 points or more. The group with no coal power has a coal "
            "share of 0 in both years, and the group with no coal data lacks a coal share for at least one of the "
            "two years.",
        )
        note(
            "How to read the line chart",
            "Every energy-transition group appears as one line, and the shaded band marks the generative-AI period "
            "from 2022. The buttons above the chart accept one group or several groups together, and the button Select all "
            "groups chooses every group at once, so the reader can compare two or three lines while the remaining "
            "lines turn grey, and a click on a line in the chart "
            "adds the group to the choice or removes it again. The colour key under the chart lists the groups "
            "that appear in colour and does not respond to clicks. The reader should compare the slope of each "
            "line before and after the start of the shaded band.",
        )
        smallest = counts.idxmin()
        st.markdown(
            f"""
**Limitation:**

- **Groups with few countries:** Groups with few countries (see the Countries column) give less reliable medians, and
  the smallest group for the selected measure ({smallest}) holds {int(counts.min())} economies, so its line can move
  sharply from year to year.
- **First year as baseline:** Every line equals 100 in the first year shown, so a small value in that year makes later
  values look large, and a different first year can change the shape of the lines.
- **Association only:** The groups follow the change of the coal share and the chart does not prove that the energy
  transition caused any digital change.
- **Individual economies:** The medians cover individual economies and use no World Bank regional aggregates.
"""
        )

        if len(groups) >= 2:
            st.markdown("#### Ranking of the groups by year")
            st.caption("Each circle shows the position of a group in the order of the median index in one year, where "
                       "rank 1 marks the highest median index, and the chart shows the order and not the size of "
                       "the gaps.")
            values, ranks = bump_ranks(trend, groups, start)
            bump_key = f"v2_rank_{digital}_{start}_{end}"
            picked = st.session_state.get(bump_key)
            points = (picked or {}).get("selection", {}).get("points", []) if isinstance(picked, dict) else []
            chosen = None
            if points:
                chosen = (int(points[0].get("curve_number", -1)), int(points[0].get("point_index", -1)))
                if not (0 <= chosen[0] < len(groups) and 0 <= chosen[1] < len(ranks)):
                    chosen = None
            st.plotly_chart(bump_chart(values, ranks, counts, start, end, chosen), key=bump_key,
                            on_select="rerun", selection_mode="points")
            if chosen:
                group, year_value = ranks.columns[chosen[0]], int(ranks.index[chosen[1]])
                st.markdown(
                    f"**{group}, {year_value}:** rank {int(ranks.iloc[chosen[1], chosen[0]])} of {len(groups)}, "
                    f"median index {values.iloc[chosen[1], chosen[0]]:.1f} ({start} = 100), based on "
                    f"{counts[group]} countries.")
            else:
                st.caption("Select a circle in the chart to see the median index of that group in that year.")
            st.markdown("#### Reading the ranking")
            note(
                "How to read the ranking chart",
                "The ranking chart uses the same median index as the line chart above, but it keeps only the order "
                "of the groups in each year, where rank 1 marks the highest median index. The chart starts one year "
                "after the first year shown because every group equals 100 in the first year. A click on a circle "
                "makes the circle grow and shows the median index of the group in that year, together with the rank "
                "and the number of countries. The order shows which group is ahead, and the line chart above "
                "shows the gap between two groups.",
            )
            st.markdown(
                """
**Limitation:**

- **Order without distance:** The ranking shows the order and not the size of the gaps, so a rank change can reflect a
  very small difference in the median index.
- **Groups left out:** The ranking leaves out groups with fewer than five countries, such as the group with no coal
  data, so it compares only the groups that appear in the chart.
"""
            )
    records_table(filtered, "v2_records")
    footer()
    download(filtered, "v2_download", "ai_era_trends_filtered.csv")


# --------------------------------------------------------------------------- #
# View 3: readiness map
# --------------------------------------------------------------------------- #
def render_readiness_map(panel: pd.DataFrame) -> None:
    footer = view_header(
        "Energy and digital readiness map",
        "percentile rank among reporting countries (0-100; lower coal share ranks higher)",
        ["EG.ELC.COAL.ZS", "EG.USE.ELEC.KH.PC", "BX.GSR.CCIS.ZS", "IT.NET.SECR.P6", "IT.NET.USER.ZS"],
        latest_observation(panel),
    )
    if footer is None:
        return
    left, middle, right = st.columns([1.2, 1.4, 1.4])
    measure = left.selectbox("Map indicator", list(an.MAP_MEASURES), index=2, key="v3_measure")
    year = middle.slider("Map year", FIRST_YEAR, LAST_YEAR, 2021, key="v3_year")
    player_start, player_end = right.slider(
        "Years in the Play bar", FIRST_YEAR, LAST_YEAR, (2016, 2022), key="v3_player",
        help="The Play button under the map steps through these years. The range always includes the Map year.")
    player_start, player_end = min(player_start, year), max(player_end, year)

    filtered = panel.loc[panel["year"] == year]
    economies = filtered["country_code"].nunique()
    ranks = cached_ranks(panel, measure, year)
    unit = an.MAP_MEASURES[measure][1]
    missing = no_data_table(panel, measure, year)
    if ranks.empty:
        st.info(f"No countries report {measure} for {year}.")
    else:
        m1, m2, m3, m4, _ = st.columns([1, 1, 1.1, 1.5, 2.4])
        m1.metric(f"Economies reporting, {year}", f"{len(ranks)}", help=f"Economies with a value for {measure} in {year}")
        m2.metric(f"Economies without data, {year}", f"{economies - len(ranks)}",
                  help="These economies have no value for the selected year, and the list below the filtered records names each of them")
        top_value, top_ties, top_names = top_summary(ranks)
        top_row = ranks.sort_values("readiness_percentile", ascending=False, kind="stable").iloc[0]
        m3.metric(f"Highest percentile, {year}", top_names[0], delta=f"{top_ties - 1} more at {top_value:.1f}" if top_ties > 1 else None,
                  delta_color="off", delta_arrow="off",
                  help=f"{top_row['country']} ({top_row['region']}) has the highest readiness percentile, {top_value:.1f}, "
                       f"for {measure} in {year}, with a value of {top_row['value']:,.2f} ({unit}). "
                       + (f"{top_ties - 1} other economies share this percentile, and the metric shows the first of them."
                          if top_ties > 1 else "No other economy shares this percentile."))
        regions = region_summary(ranks)
        lead = regions.iloc[0]
        m4.metric(f"Leading region, {year} (median)", str(lead["region"]),
                  delta=f"median {lead['median']:.1f}, {len(regions)} regions compared",
                  delta_color="off", delta_arrow="off",
                  help=f"{lead['region']} has the highest median readiness percentile, {lead['median']:.1f}, among the "
                       f"{len(regions)} regions in {year}. The median covers its {int(lead['economies'])} reporting "
                       "economies, and the table beside the map lists every region with its median.")

        years = [y for y in range(player_start, player_end + 1) if not cached_ranks(panel, measure, y).empty]
        hover = ("<b>%{text}</b><br>Year: %{customdata[2]}<br>Readiness percentile: %{z:.1f}<br>"
                 f"{measure}: " "%{customdata[0]:,.2f}<br>Unit: %{customdata[1]}<extra></extra>")
        hover_small = hover.replace("%{z:.1f}", "%{marker.color:.1f}")

        def top_table(ranked: pd.DataFrame, year_value: int) -> go.Table:
            listed = ranked.sort_values("readiness_percentile", ascending=False, kind="stable").head(5)
            return go.Table(
                domain={"x": [0.64, 0.95], "y": [0.65, 0.99]}, columnwidth=[0.6, 3, 1.5, 1.8],
                header={"values": ["#", f"Highest percentile, {year_value}", "Percentile", "Value"],
                        "align": ["left", "left", "right", "right"], "fill_color": "#e8ecf2", "height": 28,
                        "font": {"size": 12, "color": "#262730"}},
                cells={"values": [list(range(1, len(listed) + 1)), listed["country"].tolist(),
                                  [f"{v:.1f}" for v in listed["readiness_percentile"]],
                                  [f"{v:,.2f}" for v in listed["value"]]],
                       "align": ["left", "left", "right", "right"], "fill_color": "white", "height": 24,
                       "font": {"size": 12, "color": "#262730"}})

        def region_table(ranked: pd.DataFrame, year_value: int) -> go.Table:
            grouped = region_summary(ranked)
            fills = ["#fff3bf" if i == 0 else "white" for i in range(len(grouped))]
            return go.Table(
                domain={"x": [0.64, 0.95], "y": [0.10, 0.56]}, columnwidth=[3.2, 1.4, 1.4],
                header={"values": [f"Region, {year_value}", "Median", "Economies"],
                        "align": ["left", "right", "right"], "fill_color": "#e8ecf2", "height": 28,
                        "font": {"size": 12, "color": "#262730"}},
                cells={"values": [grouped["region"].tolist(), [f"{v:.1f}" for v in grouped["median"]],
                                  grouped["economies"].tolist()],
                       "align": ["left", "right", "right"], "fill_color": [fills, fills, fills], "height": 24,
                       "font": {"size": 12, "color": "#262730"}})

        def traces(year_value: int) -> list:
            ranked = cached_ranks(panel, measure, year_value)
            small = ranked["country_code"].isin(SMALL_ECONOMIES)
            drawn, marked = ranked.loc[~small], ranked.loc[small]
            def custom(frame: pd.DataFrame):
                return list(zip(frame["value"], frame["unit"], [year_value] * len(frame)))
            outline = go.Choropleth(
                locations=drawn["country_code"], z=drawn["readiness_percentile"], text=drawn["country"],
                customdata=custom(drawn), colorscale="Viridis", zmin=0, zmax=100, hovertemplate=hover,
                colorbar={"title": {"text": "Readiness percentile"}, "x": 0.985, "len": 0.8, "thickness": 14},
                marker={"line": {"width": 0.5}}, geo="geo")
            dots = go.Scattergeo(
                lon=[SMALL_ECONOMIES[c][1] for c in marked["country_code"]],
                lat=[SMALL_ECONOMIES[c][0] for c in marked["country_code"]],
                text=marked["country"], customdata=custom(marked), mode="markers", hovertemplate=hover_small,
                marker={"color": marked["readiness_percentile"], "colorscale": "Viridis", "cmin": 0, "cmax": 100,
                        "size": [5 if c in CROWDED_MARKERS else 7 for c in marked["country_code"]],
                        "line": {"width": 0.8, "color": "black"}}, showlegend=False)
            return [outline, dots, top_table(ranked, year_value), region_table(ranked, year_value)]

        note_text = ("White areas: no data reported for this indicator in the selected year. Round markers: small "
                     "economies that the map outlines cannot draw.")

        def annotations(year_value: int) -> list[dict]:
            common = {"xref": "paper", "yref": "paper", "showarrow": False, "xanchor": "left", "align": "left",
                      "font": {"size": 12, "color": "grey"}}
            top_value_y, ties_y, _ = top_summary(cached_ranks(panel, measure, year_value))
            tie_text = (f"{ties_y} economies tie at {top_value_y:.1f}, and the table shows five of them."
                        if ties_y > 5 else "")
            return [
                {**common, "x": 0, "y": 1.0, "yanchor": "bottom", "text": note_text},
                {**common, "x": 0.64, "y": 0.605, "yanchor": "middle", "text": tie_text},
                {**common, "x": 0.64, "y": 0.09, "yanchor": "top", "text": "The shaded row marks the leading region."},
            ]

        start_at = years.index(year)
        fig = go.Figure(data=traces(year), layout={"annotations": annotations(year)},
                        frames=[go.Frame(data=traces(y), layout={"annotations": annotations(y)}, name=str(y))
                                for y in years])
        fig.update_layout(
            updatemenus=[{"type": "buttons", "direction": "left", "x": 0.0, "y": 0.0, "xanchor": "left",
                          "yanchor": "top", "pad": {"t": 40, "r": 10},
                          "buttons": [
                              {"label": "Play", "method": "animate", "args": [None, {
                                  "frame": {"duration": 900, "redraw": True}, "fromcurrent": True,
                                  "transition": {"duration": 0}}]},
                              {"label": "Pause", "method": "animate", "args": [[None], {
                                  "frame": {"duration": 0, "redraw": False}, "mode": "immediate",
                                  "transition": {"duration": 0}}]}]}],
            sliders=[{"active": start_at, "x": 0.12, "len": 0.8, "pad": {"t": 30},
                      "currentvalue": {"prefix": "Year: "},
                      "steps": [{"label": str(y), "method": "animate", "args": [[str(y)], {
                          "mode": "immediate", "frame": {"duration": 0, "redraw": True},
                          "transition": {"duration": 0}}]} for y in years]}])
        fig.update_layout(height=640, margin={"t": 30, "b": 0, "l": 0, "r": 0},
                          geo={"domain": {"x": [0.0, 0.62], "y": [0.0, 1.0]}})
        st.plotly_chart(fig, key="v3_chart", config=map_config())

        st.markdown("#### Reading the readiness percentile")
        st.markdown(
            """
The readiness percentile ranks each economy against the other economies that report the same indicator in the same
year, and it runs from 0 (the lowest value among the reporting economies) to 100 (the highest value). The rank uses
one indicator at a time and does not combine the indicators into a composite score. The ranking reverses for coal
share, because a lower share of coal in electricity production counts as stronger energy readiness. The percentile
describes the position of an economy relative to its peers and does not describe the absolute level of the
indicator, so planners can use it to compare economies and to see where electricity and digital capacity are
concentrated.
"""
        )
        note(
            "How to read this map",
            "The map colours each economy by its readiness percentile for the selected indicator, where dark purple "
            "marks a low position among the reporting economies and bright yellow marks a high position. White "
            "areas mark economies without a value for the selected year, and the list under the filtered records "
            "names each of them. Round markers show small economies, such as Hong Kong SAR, Singapore and Malta, "
            "that the world outlines are too coarse to draw, and the markers use the same colour scale. The hover text shows the economy, the year, the percentile, the value and the "
            "unit. The two small tables at the right of the map list the five economies with the highest "
            "percentile and the median percentile of each region, and they change with every year while the map "
            "plays. The "
            "Play button under the map steps through the years of the Play bar, and the slider under the map jumps "
            "to a single year. The ranking movement table compares the first and the last year of the Play bar. A colour change over the years reflects the change of the economy and "
            "the change of the other economies, because the percentile is relative. The ranking table gives the "
            "full list of reporting economies.",
        )
        coal = panel.groupby("year")["coal_share_pct"].count().to_dict()
        power = panel.groupby("year")["electricity_kwh_per_capita"].count().to_dict()
        st.markdown(
            f"""
**Limitation:**

- **Incomplete coverage in later years:** Coal share comes from {coal.get(2021, 0)} economies up to 2021 and from
  only {coal.get(2022, 0)} in 2022, {coal.get(2023, 0)} in 2023 and {coal.get(2024, 0)} in 2024, and electricity use
  falls from {power.get(2023, 0)} economies in 2023 to {power.get(2024, 0)} in 2024. The dataset therefore contains
  much incomplete energy information after 2021, so the energy maps for 2022 to 2024 show a small and uneven group of
  economies, and 2021 gives the most complete energy map.
- **A changing group of economies:** The percentile compares only the economies that report in the chosen year, so
  an economy can move up or down the ranking because other economies enter or leave the data, and not because its
  own value changed. The ranking movement table has the same limit, because it compares only the economies that
  report in both the first and the last year of the Play bar.
- **Playback:** The Play button animates the map, the two side tables and the year label in the browser, and it
  skips any year without data. The summary figures, the ranking table and the filtered records follow the Map year,
  and the ranking movement table follows the range of the Play bar, so none of them updates during playback. The
  reader can pause the playback and set the Map year slider to the same year to refresh them.
- **Approximate markers:** The round markers for small economies show approximate locations and carry no
  information about area.
"""
        )
        st.markdown("#### Readiness ranking")
        st.caption(f"The table lists all {len(ranks)} reporting economies from the highest to the lowest percentile. "
                   f"It shows about 10 rows at a time, and the scroll bar reveals the rest.")
        ranking = ranks[["country", "region", "value", "unit", "readiness_percentile"]].round({"value": 2})
        ranking = ranking.rename(columns={"country": "Country", "region": "Region", "value": f"Value ({unit})",
                                          "unit": "Unit", "readiness_percentile": "Readiness percentile"})
        ranking.index = ranking.index + 1
        st.dataframe(ranking, hide_index=False, height=ROW_PIXELS * 11 + 3, key="v3_table")
        st.markdown("#### Ranking movement")
        if player_start == player_end:
            st.caption("The Play bar covers a single year, so no movement exists. Widen the range to compare two years.")
        else:
            movement = ranking_movement(panel, measure, years[0], years[-1])
            st.caption(f"The table compares the {len(movement)} economies that report in both {years[0]} and "
                       f"{years[-1]}, sorted from the largest gain in percentile points to the largest loss. "
                       "A positive change and the word Up mean that the economy moved up the ranking. The table "
                       "shows about 10 rows at a time, and the scroll bar reveals the rest.")
            movement.index = movement.index + 1
            st.dataframe(movement, hide_index=False, height=ROW_PIXELS * 11 + 3, key="v3_movement")
    records_table(filtered, "v3_records")
    with st.expander("**Economies without data**"):
        st.caption(f"{len(missing)} of {economies} economies report no value for {measure} in {year}, and the "
                   "reason for each one is listed below.")
        st.dataframe(missing, hide_index=False, height=ROW_PIXELS * (RECORD_ROWS + 1) + 3, key="v3_missing",
                     column_config={"Reason": st.column_config.TextColumn("Reason", width=640)})
    footer()
    download(filtered, "v3_download", "readiness_map_filtered.csv")


# --------------------------------------------------------------------------- #
# View 4: which comes first?
# --------------------------------------------------------------------------- #
def render_lead_lag(panel: pd.DataFrame) -> None:
    footer = view_header(
        "Which comes first? Lead-lag check",
        "Spearman rank correlation coefficient (r, from -1 to +1)",
        ["EG.ELC.COAL.ZS", "EG.USE.ELEC.KH.PC", "BX.GSR.CCIS.ZS", "IT.NET.SECR.P6",
         "IT.NET.USER.ZS", "NY.GDP.PCAP.PP.KD"],
        latest_observation(panel),
    )
    if footer is None:
        return
    left, right = st.columns(2)
    energy = left.selectbox("Energy measure", list(an.ENERGY_MEASURES), key="v4_energy")
    control = right.radio("Control for income (GDP per capita, PPP, 2015)?", ["No", "Yes"],
                          horizontal=True, key="v4_income")

    results = cached_lead_lag(panel, energy, control == "Yes")
    largest = float(results["Spearman r"].abs().max()) if results["Spearman r"].notna().any() else 0.0
    limit = min(1.0, max(0.5, math.ceil(largest * 10) / 10 + 0.1))  # axis range grows with the largest bar
    labelled = results.assign(label=results["Spearman r"].map(lambda r: "n/a" if pd.isna(r) else f"{r:+.2f}"))
    fig = px.bar(
        labelled, x="Digital measure", y="Spearman r", color="Ordering", barmode="group", text="label",
        hover_data={"Countries": True}, range_y=(-limit, limit),
        color_discrete_sequence=["#1f77b4", "#ff7f0e", "#2ca02c"],
        labels={"Spearman r": "Spearman r (earlier change vs later change)"},
    )
    fig.update_traces(
        textposition="outside", textfont={"size": 14}, cliponaxis=False,
        hovertemplate=("Digital measure: %{x}<br>Ordering: %{fullData.name}<br>"
                       "Spearman r: %{y:+.2f}<br>Countries: %{customdata[0]}<extra></extra>"))
    fig.add_hline(y=0, line_width=1.5, line_color="#555555")
    fig.update_yaxes(dtick=0.1, tickformat=".1f", gridcolor="#e3e3e3", zeroline=False)
    fig.update_xaxes(tickfont={"size": 14}, title_font={"size": 14})
    fig.update_layout(height=620, margin={"t": 40}, bargap=0.25, bargroupgap=0.06, plot_bgcolor="white",
                      legend={"orientation": "h", "y": -0.18, "title": {"text": ""}})
    st.plotly_chart(fig, key="v4_chart")
    st.markdown("#### Reading the lead-lag check")
    st.markdown(
        """
Each bar shows the Spearman rank correlation (r) between the change of one measure in an earlier period and the
change of another measure in a later period across economies, where r ranges from -1 to +1, a value of 0 means that
no association exists, and the sign gives the direction of the association. Every digital measure has three bars. The
first bar (energy change first) compares the energy change of 2015 to 2018 with the digital change of 2018 to 2021,
the second bar (digital change first) uses the same years in the opposite order, and the third bar (AI era) compares
the energy change of 2015 to 2021 with the digital change of 2021 to 2024. When the radio button above the chart is set
to Yes, the dashboard removes the effect of income first, and the results table lists the value of r without and with
this control side by side, so the reader can compare them directly.

| Comparison of the two columns of r in the results table | Meaning |
|---|---|
| The two values differ by less than 0.1 | Income has little influence on this association |
| The value with the control is clearly smaller and close to 0 | The association almost disappears after the effect of income is removed |
| The value with the control has the opposite sign | Income hides the direction of the association, so the reader should interpret it with caution |

These comparisons describe only how income changes the value of r and do not show that income is the cause of any
association, because other factors remain in the result.
"""
    )
    note(
        "How to read this chart",
        "If the energy change tends to come first, the bar for energy change first should stand clearly higher "
        "than the bar for digital change first, which uses the same years in the opposite order, and if the digital "
        "change tends to come first, the second bar should stand higher. Two bars of similar height give no clear "
        "order. The number above each bar is the value of r, and the table below the reading lists the value of r "
        "and the number of economies for every bar.",
    )
    st.markdown(
        """
**Limitation:**

- **No cause can be concluded:** A bar that stands higher shows only that the changes occur in a certain order
  together, and policy, education, investment or any other factor could drive both changes, so the reader should not
  describe any bar as the effect of energy change on digital growth or the reverse.
- **Small samples:** Each bar rests on about 80 to 150 economies, and a difference below about 0.2 between two bars
  lies within the sampling uncertainty. The value of 0.2 is a rule of thumb and does not come from a statistical test.
- **Credibility cannot be verified directly:** The dashboard reports no confidence interval or significance test, and
  the economies with data differ from bar to bar and do not form a random sample of the world, so the reader cannot
  check directly how reliable a small gap between two bars is.
- **Short periods:** The first two bars use windows of three years, which are short for changes of the energy supply.
- **Partial control for income:** The control removes only the effect of the income rank in 2015 and assumes a
  straight-line relationship, so other factors remain in the result.
- **A different third bar:** The third bar combines a six-year energy window with a three-year digital window that
  starts in 2021, so the reader should not compare its height directly with the first two bars.
"""
    )
    st.dataframe(
        results.assign(**{
            "r without income control": cached_lead_lag(panel, energy, False)["Spearman r"].to_numpy(),
            "r with income control": cached_lead_lag(panel, energy, True)["Spearman r"].to_numpy()}),
        hide_index=True, key="v4_table")
    records_table(panel, "v4_records")
    footer()
    download(panel, "v4_download", "lead_lag_panel.csv")
