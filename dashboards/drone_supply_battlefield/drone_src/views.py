"""Streamlit views.  Each principal view renders inside ``st.container(key=<view id>)`` with its own
title, unit, source attribution, latest-observation line, controls, outputs and filtered CSV download.

The wording is deliberately cautious: the page combines three sources that count different things
(SIPRI TIV, SIPRI units and Oryx vehicles), so every number names its source and unit, and no view
adds, divides or ranks one count against another."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from drone_src import analysis as an
from drone_src.data import BLOCK_LABELS, FIRST_YEAR, LAST_YEAR, MATCH_ORDER, WAR_YEARS

SOURCES = {
    "sipri": ("SIPRI Arms Transfers Database", "Stockholm International Peace Research Institute (SIPRI)"),
    "oryx_russia": ("Attack On Europe: Documenting Russian Equipment Losses During The Russian Invasion Of Ukraine",
                    "Oryx"),
    "oryx_ukraine": ("Attack On Europe: Documenting Ukrainian Equipment Losses During The Russian Invasion Of "
                     "Ukraine", "Oryx"),
}
DOWNLOAD_LABEL = "Download filtered data (CSV)"
DATE_LABEL = "Latest observation"
VIEW_TITLES = [
    "Who supplied the world's military drones, 2010-2025",
    "Which suppliers delivered drones to Russia and Ukraine, before and during the war",
    "Combat drones documented as lost in the war",
    "Delivered platforms that also appear in the loss records",
]
UNITS = [
    "SIPRI trend-indicator value (TIV, millions) or units delivered",
    "SIPRI trend-indicator value (TIV, millions)",
    "vehicles with photo or video evidence",
    "units delivered (SIPRI) and vehicles documented as lost (Oryx), two separate counts",
]
VIEW_SOURCES = [["sipri"], ["sipri"], ["oryx_russia", "oryx_ukraine", "sipri"], ["sipri", "oryx_russia", "oryx_ukraine"]]
COVERAGE = [
    "not applicable (annual data, SIPRI delivery years 2010 to 2025)",
    "not applicable (annual data, SIPRI delivery years 2010 to 2025)",
    "not applicable (cumulative counts since 24 February 2022 on the Oryx pages as retrieved on 2026-10-08, "
    "and Oryx gives no date per item)",
    "not applicable (SIPRI delivery years and cumulative Oryx counts retrieved on 2026-10-08)",
]
# One colour per main supplier, used in every view. Every other supplier is grey.
SUPPLIER_COLOURS = {"United States": "#2a78d6", "Israel": "#eb6834", "China": "#1baf7a", "Turkiye": "#c0507a",
                    "Iran": "#4a3aa7", an.OTHER: "#a9a7a1"}
SIDE_COLOURS = {"Russia": "#7a7975", "Ukraine": "#2f6f9f"}
GREY = "#a9a7a1"
# Colours for suppliers outside the five main ones, used only when few suppliers are selected.
EXTRA_COLOURS = ["#8c6d1f", "#2b9db8", "#8fb339", "#d19ab5", "#6b4f3a", "#e0b020", "#5e7fa8", "#b33a3a"]
HOVER_LABEL = {"bgcolor": "white", "bordercolor": "#c3c2b7", "align": "left", "font": {"size": 13, "color": "#24231f"}}
RECORD_ROWS = 12
ROW_PIXELS = 35


# --------------------------------------------------------------------------- #
# Shared helpers
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def cached_block_shares(frame: pd.DataFrame) -> pd.DataFrame:
    return an.block_shares(frame)


@st.cache_data(show_spinner=False)
def cached_concentration(frame: pd.DataFrame, first: int, last: int) -> dict:
    return an.concentration(frame, first, last)


def colour(supplier: str) -> str:
    return SUPPLIER_COLOURS.get(supplier, GREY)


def view_header(number: int):
    """Draw the view title and return a footer function that draws the unit, the sources and the
    latest-observation line just above the download button."""
    st.subheader(f"{number}. {VIEW_TITLES[number - 1]}", anchor=f"view-{number}")

    def footer() -> None:
        st.caption(f"Unit: {UNITS[number - 1]}")
        lines = "\n".join(f"- {SOURCES[s][0]}, {SOURCES[s][1]}" for s in VIEW_SOURCES[number - 1])
        st.caption(f"Source:\n\n{lines}")
        st.caption("Definitions, methods and limitations: [**Data, methods and limitations**](#data-methods) at the "
                   "bottom of this page.")
        st.caption(f"{DATE_LABEL}: {COVERAGE[number - 1]}")
    return footer


def note_list(label: str, items: list[str]) -> None:
    st.markdown(f"**{label}:**\n\n" + "\n".join(f"- {item}" for item in items))


def records_table(frame: pd.DataFrame, key: str) -> None:
    with st.expander("**Filtered records**"):
        st.caption(f"{len(frame):,} records match the current selection. The CSV download contains the same rows.")
        shown = frame.reset_index(drop=True)
        shown = shown.apply(lambda col: col.str.replace(";", ",", regex=False) if col.dtype == object else col)
        shown.index = shown.index + 1
        st.dataframe(shown, hide_index=False, height=ROW_PIXELS * (min(len(shown), RECORD_ROWS) + 1) + 3, key=key)


def download(frame: pd.DataFrame, key: str, name: str) -> None:
    st.download_button(DOWNLOAD_LABEL, data=frame.to_csv(index=False).encode("utf-8"), file_name=name,
                       mime="text/csv", key=key)


def layout(fig: go.Figure, height: int, x_title: str = "", y_title: str = "") -> go.Figure:
    fig.update_layout(height=height, margin={"t": 30, "l": 10, "r": 10, "b": 10}, plot_bgcolor="white",
                      hoverlabel=HOVER_LABEL, legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0})
    fig.update_xaxes(title_text=x_title, showgrid=False, zeroline=False)
    fig.update_yaxes(title_text=y_title, showgrid=True, gridcolor="#ecebe8", zeroline=False)
    return fig


def number(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}"


# --------------------------------------------------------------------------- #
# Headline (above the views)
# --------------------------------------------------------------------------- #
def render_headline(sipri: pd.DataFrame, oryx: pd.DataFrame, match: pd.DataFrame) -> None:
    last_block = sipri.loc[sipri["delivery_year"].between(2020, 2025)]
    first_block = sipri.loc[sipri["delivery_year"].between(2010, 2014)]
    now, then = cached_concentration(last_block, 2020, 2025), cached_concentration(first_block, 2010, 2014)
    war = sipri.loc[sipri["recipient"].isin(["Russia", "Ukraine"]) & sipri["delivery_year"].between(*WAR_YEARS)]
    by_side = war.groupby("recipient")["tiv_allocated"].sum()
    st.markdown("#### The answer in brief")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Top-3 suppliers' share of delivered TIV, 2020-2025", f"{now['top3_share']:.1f}%",
              f"{now['top3_share'] - then['top3_share']:+.1f} points since 2010-2014", delta_color="off")
    m2.metric("Suppliers with deliveries, 2020-2025", f"{now['suppliers']}",
              f"{now['suppliers'] - then['suppliers']:+d} since 2010-2014", delta_color="off")
    m3.metric("Delivered to Russia / Ukraine, 2022-2025 (SIPRI TIV)",
              f"{by_side.get('Russia', 0):.0f} / {by_side.get('Ukraine', 0):.0f}")
    m4.metric("Delivered platforms also documented as lost (Oryx)", f"{len(match)} platforms")
    st.markdown(
        f"**Reading:** In SIPRI's records the drone supplier market became larger and less concentrated: the three "
        f"largest suppliers delivered {then['top3_share']:.1f}% of drone TIV in 2010-2014 ({', '.join(then['top3'])}) "
        f"and {now['top3_share']:.1f}% in 2020-2025 ({', '.join(now['top3'])}). In 2022-2025 SIPRI records drone "
        f"deliveries to Russia from one supplier and to Ukraine from several. Three delivered platforms also appear "
        f"in Oryx's photo-confirmed loss lists. These are descriptions of three sources side by side and say nothing about "
        f"performance. The views below give the limits of each.")


# --------------------------------------------------------------------------- #
# View 1: supplier market over time
# --------------------------------------------------------------------------- #
def other_members(frame: pd.DataFrame, measure: str, grouped_out: list[str], years: list[int]) -> list[str]:
    """For each year, the suppliers inside the grey band with their values (shown on hover)."""
    part = frame.loc[~frame["supplier"].isin(grouped_out)]
    table = part.pivot_table(index="delivery_year", columns="supplier", values=measure, aggfunc="sum", fill_value=0)
    out = []
    for year in years:
        row = table.loc[year] if year in table.index else pd.Series(dtype=float)
        row = row[row > 0].sort_values(ascending=False)
        out.append("<br>".join(f"{s}: {v:,.1f}" for s, v in row.items()) or "none")
    return out


def market_chart(frame: pd.DataFrame, measure: str, label: str, first: int, last: int) -> go.Figure:
    annual = an.annual_by_group(frame, measure, first, last)
    split = an.split_suppliers(frame, measure)
    extra_colours = dict(zip(sorted(g for g in annual.columns if g not in an.MAIN_SUPPLIERS and g != an.OTHER),
                             EXTRA_COLOURS))
    fig = go.Figure()
    for group in annual.columns:
        fill = extra_colours.get(group) or colour(group)
        if group == an.OTHER:
            fig.add_trace(go.Scatter(
                x=annual.index, y=annual[group], name=group, stackgroup="one", mode="lines",
                line={"width": 0.8, "color": "white"}, fillcolor=fill,
                customdata=other_members(frame, measure, split, list(annual.index)),
                hovertemplate="%{x}: %{y:,.1f}<br>%{customdata}<extra>Other suppliers</extra>"))
            continue
        fig.add_trace(go.Scatter(x=annual.index, y=annual[group], name=group, stackgroup="one", mode="lines",
                                 line={"width": 0.8, "color": "white"}, fillcolor=fill,
                                 hovertemplate=f"%{{x}}: %{{y:,.1f}}<extra>{group}</extra>"))
    layout(fig, 420, "Delivery year (deliveries split equally across the listed years, approximate)", label)
    fig.update_xaxes(dtick=1 if last - first <= 8 else 2)
    return fig


def render_supplier_market(sipri: pd.DataFrame) -> None:
    footer = view_header(1)
    years = st.slider("Delivery years", min_value=FIRST_YEAR, max_value=LAST_YEAR, value=(2016, 2025),
                      key="v1_years")
    in_years = sipri.loc[sipri["delivery_year"].between(*years)]
    suppliers = sorted(in_years["supplier"].unique())
    # The supplier list follows the year range: only suppliers with deliveries in these years are offered.
    # A selection of "all" stays "all", otherwise earlier choices are kept when still available.
    previous = st.session_state.get("v1_suppliers")
    before = st.session_state.get("v1_available")
    if previous is None or before is None or set(previous) == set(before):
        st.session_state["v1_suppliers"] = suppliers
    else:
        kept = [s for s in previous if s in suppliers]
        st.session_state["v1_suppliers"] = kept if kept or not previous else suppliers
    st.session_state["v1_available"] = suppliers
    chosen = st.multiselect("Suppliers", suppliers, key="v1_suppliers",
                            help="Only suppliers with deliveries in the selected years are listed.")
    measure_label = st.radio("Measure", list(an.MEASURES), horizontal=True, key="v1_measure")
    filtered = in_years.loc[in_years["supplier"].isin(chosen)]

    if filtered.empty:
        st.info("No deliveries match the selection. Select at least one supplier.")
    else:
        c = cached_concentration(in_years, *years)
        st.caption(f"Tiles: all suppliers, SIPRI TIV, delivery years {years[0]} to {years[1]}.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Top-3 suppliers' share of TIV", f"{c['top3_share']:.1f}%", help=", ".join(c["top3"]))
        m2.metric("Concentration (HHI, 0 to 10,000)", f"{c['hhi']:,.0f}",
                  help="Sum of the squared supplier shares in %. Higher means fewer suppliers hold more of the TIV.")
        m3.metric("Suppliers with deliveries", f"{c['suppliers']}")
        m4.metric("Average TIV per year", number(c["per_year"]))
        st.plotly_chart(market_chart(filtered, an.MEASURES[measure_label], measure_label, *years), key="v1_chart")
        note_list("How to read this chart", [
            "**Bands:** each band is one supplier's deliveries in a year, stacked. The top edge is the total for the "
            "selected suppliers.",
            "**Colours:** the five coloured suppliers (United States, Israel, China, Turkiye, Iran) are the five "
            "largest over the whole period 2010-2025. They can differ from the five largest of a single year, and "
            "some of them had no deliveries in some years.",
            "**Grey band and extra bands:** with eight or fewer suppliers selected, each has its own band. With "
            "more, the others are grouped in grey as \"Other suppliers\" (hover to see who is inside), except any "
            "supplier with 5% or more of the selected total, which keeps its own band.",
            "**Measure:** TIV weighs each drone by SIPRI's estimate of its military capability, so one large armed "
            "drone counts for much more than one small loitering munition. Units count every drone equally and are "
            "dominated by one-way attack drones from 2022. The two measures tell different stories.",
            "**Tiles:** they use all suppliers in the selected years and always SIPRI TIV, whichever measure the "
            "chart shows, and they stay the same when the supplier list changes. The years are added together first, "
            "and the shares are calculated once for the whole period. Average TIV per year is the total TIV divided "
            "by the number of selected years.",
            "**Supplier list:** it shows only suppliers with deliveries in the selected years and updates when the "
            "years change.",
            "**HHI and top-3 share:** SIPRI publishes the delivery records, and the dashboard calculates both from "
            "them. HHI is the sum of the squared supplier shares in % and runs from near 0 (many equal suppliers) to "
            "10,000 (one supplier). Use it to compare periods with each other.",
        ])
        st.markdown("**Context: supplier share of delivered TIV by block of years (%, all suppliers, 2010-2025)**")
        st.caption("This table always covers the three full blocks and stays the same when the controls change. The "
                   "last block has six years, so compare the shares with each other and leave the totals aside.")
        st.table(cached_block_shares(sipri).T.style.format("{:.1f}"))
        st.markdown("**Selected suppliers in the selected years**")
        st.dataframe(an.supplier_table(filtered, in_years).style.format(
            {"SIPRI TIV (millions)": "{:,.1f}", "Units": "{:,.0f}", "Share of all suppliers' TIV (%)": "{:.1f}"}),
            hide_index=True, key="v1_table")
        st.info(f"**In this selection:** {c['suppliers']} suppliers delivered {number(c['total'])} TIV to "
                f"{c['recipients']} recipients in {years[0]}-{years[1]}. The three largest ({', '.join(c['top3'])}) "
                f"delivered {c['top3_share']:.1f}% of it (HHI {c['hhi']:,.0f}).")
        note_list("Limitation", [
            "**Trend-indicator value (TIV):** SIPRI's index of the military capability transferred, which is a "
            "different measure from price, sales value or market size.",
            "**Definition of supplier:** the country that delivered the drone in SIPRI's record. Domestic production "
            "and use fall outside the data.",
            "**Approximate years:** SIPRI lists the years of delivery and often leaves out the number per year, so "
            "each deal's units and TIV are split equally across its years. A deal, such as a long supply "
            "contract, can be delivered over several years. For example, 10 units and 3.0 TIV delivered in 2013 "
            "and 2014 appear as 5 units and 1.5 TIV in each of the two years. Most drone deals carry SIPRI's "
            "uncertainty flag (column `delivery_uncertain`).",
            "**Recorded transfers:** SIPRI records the transfers it can identify from open sources. Some countries "
            "may keep their transfers unrecorded or undisclosed, so a missing supplier or an empty year can still "
            "hide deliveries.",
            "**Scope of SIPRI:** major arms, meaning drones of at least 150 kg plus loitering munitions and one-way "
            "attack drones. Small commercial drones fall outside the data.",
            "**Early years:** in the first years of the period only a few suppliers and deals are recorded, so one "
            "deal can change the shares and the HHI a lot.",
        ])
        records_table(filtered, "v1_records")
    footer()
    download(filtered, "v1_download", "sipri_deliveries_v1_filtered.csv")


# --------------------------------------------------------------------------- #
# View 2: supplier -> recipient flows
# --------------------------------------------------------------------------- #
SANKEY_PAD = 22
SANKEY_LABEL = {"size": 13, "color": "#24231f"}


def stack(values: list[float], k: float, top: float, area: float) -> list[float]:
    """Vertical centres (fractions of the plot height) of nodes stacked downwards from a starting height."""
    centres = []
    for v in values:
        centres.append((top + v * k / 2) / area)
        top += v * k + SANKEY_PAD
    return centres


def sankey(frame: pd.DataFrame) -> go.Figure:
    """Supplier to recipient flows. The names sit outside the diagram, on the left for suppliers and on the
    right for recipients, so that they never overlap the bands. Suppliers are ordered by the recipient they
    mainly serve, so that the bands cross as little as possible."""
    links = an.flows(frame)
    target_totals = links.groupby("recipient")["tiv"].sum().sort_values(ascending=False)
    targets = list(target_totals.index)
    rank = {name: i for i, name in enumerate(targets)}
    by_source = links.assign(weighted=links["recipient"].map(rank) * links["tiv"]).groupby("source")
    source_table = pd.DataFrame({"tiv": by_source["tiv"].sum(), "pos": by_source["weighted"].sum() / by_source["tiv"].sum()})
    source_table = source_table.sort_values(["pos", "tiv"], ascending=[True, False])
    sources = list(source_table.index)
    index = {name: i for i, name in enumerate(sources)}
    index.update({f"to:{name}": len(sources) + i for i, name in enumerate(targets)})

    height = max(380, 34 * len(sources) + 70)
    area = height - 30                       # plot height in pixels (top margin 20, bottom margin 10)
    k = (area - SANKEY_PAD * (max(len(sources), len(targets)) - 1)) / float(source_table["tiv"].sum())
    y = (stack(list(source_table["tiv"]), k, 0.0, area)
         + stack(list(target_totals.values), k, 0.0, area))
    x = [0.001] * len(sources) + [0.999] * len(targets)
    names = sources + targets

    def rgba(hex_colour: str, alpha: float = 0.45) -> str:
        h = hex_colour.lstrip("#")
        return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {alpha})"

    fig = go.Figure(go.Sankey(
        arrangement="fixed",
        node={"label": [""] * len(names), "customdata": names, "pad": SANKEY_PAD, "thickness": 18, "x": x, "y": y,
              "color": [colour(s) for s in sources] + ["#5f5e5a"] * len(targets),
              "hovertemplate": "%{customdata}: %{value:,.1f} TIV<extra></extra>"},
        link={"source": [index[s] for s in links["source"]], "target": [index[f"to:{r}"] for r in links["recipient"]],
              "value": links["tiv"].round(3), "color": [rgba(colour(s)) for s in links["source"]],
              "customdata": [f"{a} to {b}" for a, b in zip(links["source"], links["recipient"])],
              "hovertemplate": "%{customdata}: %{value:,.1f} TIV<extra></extra>"},
    ))
    for name, centre in zip(sources, y[:len(sources)]):
        fig.add_annotation(x=0, y=1 - centre, xref="paper", yref="paper", text=name, showarrow=False,
                           xanchor="right", yanchor="middle", xshift=-8, font=SANKEY_LABEL)
    for name, centre in zip(targets, y[len(sources):]):
        fig.add_annotation(x=1, y=1 - centre, xref="paper", yref="paper", text=f"{name} ({target_totals[name]:,.1f})",
                           showarrow=False, xanchor="left", yanchor="middle", xshift=8, font=SANKEY_LABEL)
    fig.update_layout(height=height, margin={"t": 20, "l": 170, "r": 140, "b": 10},
                      hoverlabel=HOVER_LABEL, font={"size": 13})
    return fig


def year_ranges(years: list[int]) -> str:
    """'2011-2012, 2015-2017 and 2020' from a sorted list of years."""
    runs, start = [], 0
    for i in range(1, len(years) + 1):
        if i == len(years) or years[i] != years[i - 1] + 1:
            first, last = years[start], years[i - 1]
            runs.append(f"{first}" if first == last else f"{first}-{last}")
            start = i
    return runs[0] if len(runs) == 1 else ", ".join(runs[:-1]) + " and " + runs[-1]


TYPE_COLOURS = {"One-way attack": "#7a5195", "Loitering munition": "#ef5675", "Armed": "#ffa600",
                "Reconnaissance": "#4a8fa8"}
TYPE_STACK = ["One-way attack", "Loitering munition", "Armed", "Reconnaissance"]


def types_chart(frame: pd.DataFrame) -> go.Figure:
    """Units delivered per recipient, split by drone type (units, because TIV hides cheap one-way attack drones)."""
    units = frame.groupby(["recipient", "drone_type"])["units_allocated"].sum().unstack(fill_value=0)
    units = units.reindex(columns=TYPE_STACK, fill_value=0)
    units = units.loc[units.sum(axis=1).sort_values().index]
    fig = go.Figure()
    for kind in TYPE_STACK:
        values = units[kind]
        fig.add_trace(go.Bar(y=units.index, x=values, name=kind, orientation="h", marker_color=TYPE_COLOURS[kind],
                             text=[f"{v:,.0f}" if v >= 0.06 * units.sum(axis=1).max() else "" for v in values],
                             textposition="inside", insidetextanchor="middle",
                             hovertemplate="%{y}<br>" + kind + ": %{x:,.0f} units<extra></extra>"))
    layout(fig, 120 + 60 * len(units), x_title="Units delivered according to SIPRI")
    fig.update_layout(barmode="stack", margin={"t": 40, "l": 10, "r": 10, "b": 10}, legend_traceorder="normal")
    fig.update_yaxes(showgrid=False, automargin=True)
    fig.update_xaxes(showgrid=True, gridcolor="#ecebe8")
    return fig


def render_war_flows(sipri: pd.DataFrame) -> None:
    footer = view_header(2)
    recipients = sorted(sipri["recipient"].unique())
    chosen = st.multiselect("Recipients", recipients, default=["Russia", "Ukraine"], key="v2_recipients",
                            help="Russia and Ukraine are preselected. Add or remove any recipient in SIPRI's records.")
    years = st.slider("Delivery years", min_value=FIRST_YEAR, max_value=LAST_YEAR, value=WAR_YEARS, key="v2_years")
    filtered = sipri.loc[sipri["recipient"].isin(chosen) & sipri["delivery_year"].between(*years)]

    if filtered.empty:
        st.info("No deliveries match the selection. Select at least one recipient with deliveries in these years.")
    else:
        by_recipient = filtered.groupby("recipient")["tiv_allocated"].sum().sort_values(ascending=False)
        by_supplier = filtered.groupby("supplier")["tiv_allocated"].sum().sort_values(ascending=False)
        m1, m2, m3 = st.columns(3)
        m1.metric("Delivered TIV to the selected recipients", number(by_recipient.sum()))
        m2.metric("Suppliers", f"{len(by_supplier)}")
        m3.metric("Recipients with deliveries", f"{len(by_recipient)}")
        st.plotly_chart(sankey(filtered), key="v2_chart")
        gaps = [y for y in range(years[0], years[1] + 1) if y not in set(filtered["delivery_year"])]
        if gaps:
            st.caption(f"**Years without SIPRI delivery records for the selected recipients:** {year_ranges(gaps)}. "
                       "A year without a record can still hide deliveries (see Recorded transfers below).")
        st.markdown("**Drone types delivered to the selected recipients (units)**")
        st.plotly_chart(types_chart(filtered), key="v2_types")
        type_table = (filtered.groupby(["recipient", "drone_type"], as_index=False)["units_allocated"].sum()
                      .pivot(index="recipient", columns="drone_type", values="units_allocated").fillna(0)
                      .reindex(columns=TYPE_STACK, fill_value=0))
        type_table["All types"] = type_table.sum(axis=1)
        type_table = type_table.sort_values("All types", ascending=False).rename_axis("Recipient").reset_index()
        st.dataframe(type_table.style.format({c: "{:,.0f}" for c in TYPE_STACK + ["All types"]}), hide_index=True,
                     key="v2_types_table")
        note_list("How to read this chart", [
            "**Flows:** each band runs from a supplier (left) to a recipient (right), and its width is the delivered "
            "TIV in the selected years. The number after a recipient is its total.",
            "**Preset:** Russia and Ukraine in 2022-2025 are preselected, because the full-scale invasion of Ukraine began "
            "on 24 February 2022. Move the years to see deliveries before the war, or choose other recipients to "
            "compare.",
            "**Order of suppliers:** suppliers are ordered by the recipient they mainly serve, so that the bands cross "
            "as little as possible. The names stand outside the diagram.",
            "**Years:** the chart uses TIV in the selected years. Each deal's TIV is split equally across its "
            "delivery years, so a single year is approximate.",
            "**Drone types:** the second chart counts drones delivered (one drone is one unit) and colours each bar by "
            "drone type. The width of a band in the diagram above uses TIV, so the two charts give different views "
            "of the same deliveries.",
            "**Grouping:** when more than seven suppliers are selected, the smaller ones are shown as "
            "\"Other suppliers\". The table and the download keep every supplier.",
        ])
        pairs = (filtered.groupby(["supplier", "recipient"], as_index=False)
                 .agg(tiv=("tiv_allocated", "sum"), units=("units_allocated", "sum"),
                      designations=("weapon_designation", lambda s: ", ".join(sorted(set(s)))))
                 .sort_values("tiv", ascending=False)
                 .rename(columns={"supplier": "Supplier", "recipient": "Recipient", "tiv": "SIPRI TIV (millions)",
                                  "units": "Units", "designations": "Designations (SIPRI)"}))
        st.dataframe(pairs.style.format({"SIPRI TIV (millions)": "{:,.1f}", "Units": "{:,.0f}"}), hide_index=True,
                     key="v2_table")
        lines = []
        for recipient, total in by_recipient.head(4).items():
            part = filtered.loc[filtered["recipient"] == recipient].groupby("supplier")["tiv_allocated"].sum()
            part = part.sort_values(ascending=False)
            top = ", ".join(f"{s} {v / total * 100:.0f}%" for s, v in part.head(3).items())
            lines.append(f"{recipient}: {number(total)} TIV from {len(part)} supplier{'s' if len(part) > 1 else ''} "
                         f"({top})")
        st.info(f"**In this selection ({years[0]}-{years[1]}):**\n\n" + "\n".join(f"- {line}" for line in lines))
        note_list("Limitation", [
            "**Trend-indicator value (TIV):** SIPRI's index of the military capability transferred, which is a "
            "different measure from price, sales value or market size.",
            "**Definition of supplier and recipient:** the countries or organisations that SIPRI records as "
            "delivering and receiving the drone. Domestic production and use fall outside the data.",
            "**Recorded transfers:** SIPRI records transfers it can identify from open sources. Domestic "
            "production, which is large in Ukraine, and unreported transfers fall outside the data.",
            "**Licensed production:** SIPRI notes that some Iranian designs delivered to Russia are also assembled "
            "or produced under licence in Russia. SIPRI's estimate of those deliveries is uncertain.",
            "**Drone type labels:** the type of each drone comes from SIPRI's weapon description, grouped into four "
            "classes by this dashboard. The grouping is a dashboard classification and carries no official SIPRI "
            "category.",
            "**Scope of the chart:** it shows who delivered to whom and leaves the legality, purpose and use of "
            "any transfer unassessed.",
        ])
        records_table(filtered, "v2_records")
    footer()
    download(filtered, "v2_download", "sipri_deliveries_v2_filtered.csv")


# --------------------------------------------------------------------------- #
# View 3: documented losses
# --------------------------------------------------------------------------- #
# One colour per design country (as given by Oryx), shared by both panels.
ORIGIN_COLOURS = {"Turkey": "#c0507a", "Iran": "#4a3aa7", "Russia": "#8c6d1f", "Ukraine": "#2b9db8"}


def loss_chart(frame: pd.DataFrame) -> go.Figure:
    """One bar per platform and side. The bar colour is the design country, as given by Oryx."""
    sides = [s for s in ["Ukraine", "Russia"] if s in set(frame["side"])]
    fig = make_subplots(rows=1, cols=len(sides), subplot_titles=[f"Lost by {s}" for s in sides],
                        horizontal_spacing=0.25)
    shown: set[str] = set()
    for i, side in enumerate(sides, start=1):
        part = frame.loc[frame["side"] == side]
        counts = (part.groupby(["system", "origin_country"])["n_items"].sum().reset_index()
                  .sort_values("n_items"))
        matched = set(part.loc[part["also_in_sipri"], "system"])
        counts["label"] = [f"{name}  (also in SIPRI deliveries)" if name in matched else name
                           for name in counts["system"]]
        for origin, group in counts.groupby("origin_country", sort=False):
            fig.add_trace(go.Bar(
                x=group["n_items"], y=group["label"], orientation="h", name=origin,
                legendgroup=origin, showlegend=origin not in shown, marker_color=ORIGIN_COLOURS.get(origin, GREY),
                text=group["n_items"], textposition="outside", cliponaxis=False,
                customdata=[origin] * len(group),
                hovertemplate="%{y}<br>Designed by %{customdata}: %{x} vehicles<extra></extra>"), row=1, col=i)
            shown.add(origin)
        fig.update_yaxes(categoryorder="array", categoryarray=list(counts["label"]), row=1, col=i)
    layout(fig, 170 + 36 * frame.groupby("side")["system"].nunique().max())
    top = float(frame.groupby(["side", "system"])["n_items"].sum().max()) * 1.15
    fig.update_layout(barmode="overlay", legend={"orientation": "h", "yanchor": "bottom", "y": 1.12, "x": 0,
                                                  "title": {"text": "Designed by:"}})
    fig.update_xaxes(title_text="vehicles with photo or video evidence", showgrid=True, gridcolor="#ecebe8",
                     range=[0, top])
    fig.update_yaxes(showgrid=False, automargin=True)
    return fig


def render_losses(oryx: pd.DataFrame, sipri: pd.DataFrame) -> None:
    footer = view_header(3)
    chosen = st.multiselect("Side that lost the drone", ["Russia", "Ukraine"], default=["Russia", "Ukraine"],
                            key="v3_sides")
    filtered = oryx.loc[oryx["side"].isin(chosen)]

    if filtered.empty:
        st.info("No documented losses match the selection. Select at least one side.")
    else:
        total = int(filtered["n_items"].sum())
        matched = int(filtered.loc[filtered["also_in_sipri"], "n_items"].sum())
        m1, m2, m3 = st.columns(3)
        m1.metric("Combat drones documented as lost", f"{total}")
        m2.metric("Of which platforms also in SIPRI deliveries", f"{matched}")
        m3.metric("Platforms listed", f"{filtered['system'].nunique()}")
        st.plotly_chart(loss_chart(filtered), key="v3_chart")
        status = filtered.groupby(["side", "status"])["n_items"].sum().unstack(fill_value=0)
        st.markdown("**Status as recorded by Oryx (vehicles)**")
        st.table(status)
        note_list("How to read this chart", [
            "**Bars:** each bar is the number of vehicles of one platform that Oryx lists with photo or video "
            "evidence, split by the side that lost them.",
            "**Bar colour:** the country that designed the platform, as given by Oryx (see \"Designed by\" above the "
            "chart). It can differ from the country that delivered the platform, because the supplier appears only "
            "in SIPRI's records.",
            "**Also in SIPRI deliveries:** marks a platform that SIPRI also records as delivered to the same side "
            "(see the platform comparison below).",
            "**Status:** the table under the chart gives Oryx's status labels (destroyed, damaged, captured) by side.",
            "**Tiles:** the first counts vehicles, the second counts vehicles of platforms that also appear in SIPRI "
            "deliveries, and the third counts platforms.",
        ])
        recent = sipri.loc[sipri["delivery_year"].between(2020, 2025)]
        units = an.type_shares(recent, "units_allocated")
        st.info(f"**In this selection:** Oryx lists {total} combat drones, {matched} of them platforms that SIPRI also "
                f"records as delivered. **What this list leaves out:** Oryx's category \"Unmanned Combat Aerial "
                f"Vehicles\" excludes loitering munitions and one-way attack drones, yet these were "
                f"{units['One-way attack'] + units['Loitering munition']:.0f}% of the drone units delivered in "
                f"2020-2025 according to SIPRI ({units['One-way attack']:.0f}% one-way attack drones such as "
                f"Shahed-type, {units['Loitering munition']:.0f}% loitering munitions). The list therefore covers only "
                f"the kinds of drone that made up a small share of the units delivered.")
        note_list("Limitation", [
            "**Coverage of Oryx:** Oryx lists losses that have photo or video evidence, which makes the counts a "
            "sample of visually confirmed records. Official claims of drones destroyed reach into the hundreds of "
            "thousands, mostly small FPV and commercial drones outside the Unmanned Combat Aerial Vehicles category. "
            "The view therefore serves platform and origin comparison. Totals and side-to-side loss ratios fall "
            "outside what the data can support.",
            "**Status:** counts include items that Oryx labels destroyed, damaged, abandoned or captured, so a count "
            "is a number of documented items with the manner of each loss left open.",
            "**Dates and cause:** Oryx gives a total per item without a date, and an image shows that a drone was "
            "lost, which leaves how, by whom and when unknown.",
            "**Identification:** Oryx identifies the platform from images, and the dashboard takes that "
            "identification as given.",
            "**Scope of Oryx:** combat drones with visual evidence only. Loitering munitions and one-way attack "
            "drones, which made up most of the drone units SIPRI records as delivered in 2020-2025, fall outside "
            "the list.",
            "**Country of design:** the bar colour describes where the design comes from and leaves the "
            "delivering country open.",
        ])
        records_table(filtered, "v3_records")
    footer()
    download(filtered, "v3_download", "oryx_drone_losses_filtered.csv")


# --------------------------------------------------------------------------- #
# View 4: delivered platforms next to documented losses
# --------------------------------------------------------------------------- #
def match_chart(frame: pd.DataFrame) -> go.Figure:
    frame = frame.iloc[::-1]
    labels = [f"{p}<br>({s} to {r})" for p, s, r in zip(frame["platform"], frame["supplier"], frame["recipient"])]
    colours = [colour(s) for s in frame["supplier"]]
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.12, shared_yaxes=True,
                        subplot_titles=["Units delivered according to SIPRI", "Vehicles documented as lost (Oryx)"])
    earlier = frame["delivered_units"] - frame["delivered_units_2022_2025"]
    fig.add_trace(go.Bar(x=frame["delivered_units_2022_2025"], y=labels, orientation="h", name="Delivered 2022-2025",
                         marker_color=colours, hovertemplate="%{y}<br>%{x:.0f} units delivered in 2022-2025 (SIPRI, split equally across delivery years)<extra></extra>"),
                  row=1, col=1)
    fig.add_trace(go.Bar(x=earlier, y=labels, orientation="h", name="Delivered before 2022",
                         marker={"color": colours, "pattern": {"shape": "/"}, "opacity": 0.45},
                         hovertemplate="%{y}<br>%{x:.0f} units delivered before 2022 (SIPRI)<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Bar(x=frame["documented_lost"], y=labels, orientation="h", name="Documented as lost",
                         marker_color=colours, text=frame["documented_lost"], textposition="outside",
                         cliponaxis=False, showlegend=False,
                         hovertemplate="%{y}<br>%{x} vehicles documented as lost (Oryx, photo or video evidence)<extra></extra>"), row=1, col=2)
    layout(fig, 190 + 70 * len(frame))
    fig.update_layout(barmode="stack", margin={"t": 40, "l": 10, "r": 10, "b": 10},
                      legend={"orientation": "h", "yanchor": "top", "y": -0.12, "x": 0})
    # One scale for both panels, so a bar's length is never stretched to look like the other count.
    top = float(max(frame["delivered_units"].max(), frame["documented_lost"].max())) * 1.1
    fig.update_xaxes(showgrid=True, gridcolor="#ecebe8", range=[0, top])
    fig.update_yaxes(showgrid=False, automargin=True)
    return fig


def render_platform_match(match: pd.DataFrame) -> None:
    footer = view_header(4)
    chosen = st.multiselect("Platforms", MATCH_ORDER, default=MATCH_ORDER, key="v4_platforms")
    filtered = match.loc[match["platform"].isin(chosen)]

    if filtered.empty:
        st.info("No platforms match the selection. Select at least one platform.")
    else:
        st.plotly_chart(match_chart(filtered), key="v4_chart")
        table = filtered[["platform", "supplier", "recipient", "first_delivery_year", "last_delivery_year",
                          "delivered_units", "delivered_units_2022_2025", "documented_lost", "match_basis"]].rename(
            columns={"platform": "Platform", "supplier": "Supplier", "recipient": "Recipient",
                     "first_delivery_year": "First delivery", "last_delivery_year": "Last delivery",
                     "delivered_units": "Units delivered (SIPRI)", "delivered_units_2022_2025": "of which 2022-2025",
                     "documented_lost": "Documented as lost (Oryx)", "match_basis": "Why the records are matched"})
        st.dataframe(table.style.format({"Units delivered (SIPRI)": "{:.0f}", "of which 2022-2025": "{:.0f}"}),
                     hide_index=True, key="v4_table")
        note_list("How to read this chart", [
            "**Two panels:** the left panel shows units delivered according to SIPRI (solid for 2022-2025, hatched "
            "for earlier years). The right panel shows vehicles documented as lost by Oryx. Both panels share one "
            "scale, so bar lengths are directly comparable.",
            "**Unit:** both panels count drones, with one drone as one unit. The left panel splits each SIPRI deal "
            "equally across its delivery years.",
            "**Colour:** the bar colour shows the supplying country.",
            "**Matching:** a row appears when SIPRI and Oryx list the same platform for the receiving side. The last "
            "table column gives the basis of each match.",
        ])
        def span(r) -> str:
            first, last = r.first_delivery_year, r.last_delivery_year
            return f"{first}" if first == last else f"{first}-{last}"
        rows = [f"{r.platform} ({r.supplier} to {r.recipient}): {r.delivered_units:.0f} units delivered in "
                f"{span(r)}, {r.documented_lost} documented as lost" for r in filtered.itertuples()]
        bullets = "\n".join(f"- {row}" for row in rows)
        context = ("\n\nSearcher-2 / Forpost was delivered before 2022 and appears as context."
                   if "Searcher-2 / Forpost" in set(filtered["platform"]) else "")
        st.info("**In this selection:**\n\n" + bullets + context)
        note_list("Limitation", [
            "**Different counts:** SIPRI records delivered units and Oryx records losses with photo or video "
            "evidence. The two come from different methods and periods.",
            "**Coverage of Oryx:** Oryx counts form a sample of visually confirmed records. Dividing one count by "
            "the other would give a figure with no meaning as a loss rate or a performance measure.",
            "**Matched platforms:** three platforms appear in both sources. Most Russian drone deliveries in SIPRI "
            "are Shahed-type one-way attack drones, which fall outside Oryx's Unmanned Combat Aerial Vehicles category.",
            "**Uncertain deliveries:** SIPRI marks the delivery numbers of all three deals as uncertain.",
            "**Status:** counts include items that Oryx labels destroyed, damaged, abandoned or captured, so a count "
            "is a number of documented items with the manner of each loss left open.",
            "**Approximate years:** units per delivery year are an equal split of each deal, so the yearly pattern "
            "is approximate.",
        ])
        records_table(filtered, "v4_records")
    footer()
    download(filtered, "v4_download", "platform_match_filtered.csv")
