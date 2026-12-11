from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from oil_src import analysis as an
from oil_src.data import DATASETS, PERIODS, REFERENCE_YEARS, load
from oil_src.views import (
    PUBLISHER,
    SOURCES,
    VIEW_LABELS,
    VIEW_TITLES,
    render_crude_buffer,
    render_headline,
    render_regional,
    render_regional_barrels,
    render_stock_price,
    render_stock_range,
)


QUESTION = (
    "How did United States commercial crude oil, gasoline, distillate fuel oil, jet fuel and Strategic Petroleum "
    "Reserve stocks move around the 2020 COVID-19 demand collapse, the 2022 Russia-Ukraine war and the 2026 US-Iran "
    "conflict, and how much of that buffer remained by September 2026 compared with the 2019-2025 range?"
)
AUDIENCE = (
    "Fuel procurement and supply-risk managers at large United States fuel buyers, such as airlines, trucking "
    "companies and freight fleets"
)
AUDIENCE_TASKS = [
    "Deciding whether to buy forward, hold their own stocks or rely on suppliers",
    "Comparing pricing risk across different periods of time, for planning or for comparison as the need arises",
]


@st.cache_data(show_spinner=False)
def load_data(name: str, path: str) -> pd.DataFrame:
    return load(name, Path(path))


def data_path(name: str) -> Path:
    sample, processed = DATASETS[name]
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"
    if sample_mode or not processed.exists():
        return sample
    return processed


stocks = load_data("product_stocks", str(data_path("product_stocks")))
buffer = load_data("crude_buffer", str(data_path("crude_buffer")))
regional = load_data("regional_stocks", str(data_path("regional_stocks")))

weeks = stocks.drop_duplicates("date")
spread = (weeks["brent_usd_bbl"] - weeks["wti_usd_bbl"]).groupby(weeks["year"]).mean()
spread_2026 = spread.loc[2026]
spread_low, spread_high = spread.loc[2019:2025].min(), spread.loc[2019:2025].max()
latest = buffer["date"].max()
first = buffer["date"].min()

st.set_page_config(page_title="United States oil inventories as a shock absorber", layout="wide")
st.title("United States oil inventories as a shock absorber, 2019-2026")
st.markdown(f"**Question:** {QUESTION}")
st.markdown(f"**Audience:** {AUDIENCE}:\n\n" + "\n".join(f"- {task}" for task in AUDIENCE_TASKS))
st.markdown(
    f"""
**Data coverage**

- **Scope:** The dashboard covers {weeks['date'].nunique()} weeks from {first} to {latest}, with weekly stocks
  from the U.S. Energy Information Administration (EIA) and weekly means of the daily Brent and West Texas
  Intermediate spot prices that EIA publishes.
- **Stocks:** The analysis uses the national stocks of distillate fuel oil, kerosene-type jet fuel, total gasoline,
  commercial crude oil and Cushing crude oil, the Strategic Petroleum Reserve, and the distillate and jet fuel stocks
  of the five Petroleum Administration for Defense Districts (PADD).
- **Reference range:** Every stock is compared with the lowest, mean and highest value of the same week of the year
  in {REFERENCE_YEARS[0]} to {REFERENCE_YEARS[1]}.
- **Complete weeks:** Every stock series used covers every week, and every week has at least three Brent
  trading days. The section [Data, methods and limitations](#data-methods) at the bottom of this page gives the
  details.
"""
)
st.markdown(
    f"""
**Why a United States view**

- **Weekly and current data:** The EIA weekly stock series end in the week ending {latest}, while the international
  statistics of EIA are monthly and end several months earlier, so only the United States data can follow the 2026
  conflict week by week.
- **Products, regions and the reserve:** The weekly data separate crude oil, gasoline, distillate fuel oil and jet
  fuel, the five PADD regions and the Strategic Petroleum Reserve, which the international sources in the same
  extract leave out.
- **The audience:** The audience buys fuel in the United States, so the stocks that supply its purchases are the
  United States stocks shown here.

  The two tasks it faces shape what the dashboard shows. Deciding whether to buy forward, hold stocks or rely on
  suppliers needs the product, regional and reserve detail that only the weekly United States data carry (the fuel stock,
  reserve and regional views). Comparing pricing risk across periods needs weekly data recent enough to cover the 2026 conflict and a
  working filter for any date range or event period (the fuel stock, price and regional views), with every chart open to a new period.

  These tasks also shape how the dashboard is built. It is deployed as an interactive, self-service tool: the reader
  chooses the product, the dates or the event, and the metrics, charts and CSV download update together, so a
  manager can repeat the comparison for a new period without asking an analyst to rebuild it.

**Limitation:**

- **United States scope:** The dashboard describes United States stocks only, so the stocks of Europe or Asia need
  their own evidence before a reader outside the United States assumes the same buffer.
- **A partly shielded market:** The weekly Brent price exceeded the weekly West Texas Intermediate price by
  \\${spread_2026:.1f} per barrel on average in 2026, against \\${spread_low:.1f} to \\${spread_high:.1f} per
  barrel per year in 2019 to 2025, which suggests that the United States market was less tight than the world
  market. The spread also reflects transport costs, export capacity and crude quality, and United States stocks may
  look less alarming than the world situation.
- **Stocks and crude oil prices only:** The data hold stock positions and crude oil spot prices, so weekly demand,
  futures prices and fuel prices lie outside the dashboard.
"""
)
st.info(
    """
### How to read this dashboard

- **Normal range:** Each stock is compared with the same week of the year in 2019 to 2025, which removes the normal
  seasonal pattern.
- **Event periods:** COVID-19 ran from 11 March 2020 to 5 May 2023, and the Russia-Ukraine war (from 24 February
  2022) and the US-Iran conflict (from 28 February 2026) continue, so the events overlap. The section What does this
  question mean? gives the dates and their sources.
- **Associations in time:** The relationships shown here describe how stocks and prices moved together, and a
  cause in either direction needs further evidence.
"""
)
with st.expander("What does this question mean?"):
    windows = "\n".join(
        f"| {label} | {event['start']} | {event['end'] or 'continuing (latest week ' + event['last'] + ')'} | "
        f"{event['first']} to {event['last']} |" for label, event in an.EVENTS.items())
    phases = "\n".join(f"| {label} | {start} to {end} |" for label, start, end in PERIODS)
    st.markdown(
        f"""
**Event periods:** The dashboard follows three events that put the oil market under stress. The table gives the
first and the last day of each event and the weeks that belong to it, where a week ends on a Friday, as in the EIA
weekly data. A week belongs to an event when its Friday lies on or after the first day and, for COVID-19, on or
before the last day.

| Event | First day | Last day | Weeks |
|---|---|---|---|
{windows}

**Overlapping events:** The events overlap. COVID-19 and the Russia-Ukraine war overlap from 24 February 2022 to
5 May 2023, and the Russia-Ukraine war and the US-Iran conflict overlap from 28 February 2026 to the latest week.
COVID-19 and the US-Iran conflict never overlap. The fuel stock, reserve and regional barrel charts show each event in its
own lane above the chart, the reserve view splits the weeks into the following separate periods, each named after
every event under way, and the stock and price view colours each week by the latest event to have begun among the
events under way:

| Period | Weeks |
|---|---|
{phases}

**Dates of the events:** The dates come from official announcements or news reports.

- **COVID-19, 11 March 2020 to 5 May 2023:** The World Health Organization Director-General announced at a media
  briefing on 11 March 2020 that COVID-19 could be characterised as a pandemic
  ([WHO, 2020](https://www.who.int/news-room/speeches/item/who-director-general-s-opening-remarks-at-the-media-briefing-on-covid-19---11-march-2020)).

  On 5 May 2023, the Director-General declared an end to COVID-19 as a global health emergency
  ([WHO, 2023](https://news.un.org/en/story/2023/05/1136367)).
- **Russia-Ukraine war, from 24 February 2022:** The President of Russia announced the decision to carry out a
  "special military operation" in Ukraine, which began the full-scale invasion, and the war continues
  ([President of Russia, 2022](http://en.kremlin.ru/events/president/news/67843)).
- **US-Iran conflict, from 28 February 2026:** The United States and Israel launched strikes on Iran on Saturday
  28 February 2026, and the first trading day after the strikes was Monday 2 March 2026
  ([ABC News, 2026](https://abcnews.com/International/4-phases-iran-war-key-moments-start-epic/story?id=132703824)).
  The dashboard describes oil stocks and prices during the conflict only.

**Buffer:** The term refers to the stocks that can supply the market when production or imports fall, namely the
commercial stocks that companies hold and the Strategic Petroleum Reserve that the United States government holds.

**Distillate fuel oil:** EIA defines distillate fuel oil as a general classification of petroleum fractions that
includes diesel fuels and fuel oils, so it covers the diesel fuel of trucks and the heating oil of homes.

**Kerosene-type jet fuel:** EIA defines this product as a kerosene-based product with fixed limits on its
distillation temperatures, and airlines use it as jet fuel, so it is the stock that matters to airlines.

**Strategic Petroleum Reserve (SPR):** EIA defines the reserve as petroleum stocks that the Federal Government holds
for use during periods of major supply interruption.

**Cushing crude oil:** Cushing, Oklahoma, is the delivery point of the West Texas Intermediate price, so the stocks
at Cushing show how much crude oil lies at the hub that sets the United States crude oil price.

**Brent:** the North Sea crude oil price that serves as the main world benchmark, and the price this dashboard uses
for the world market.

**PADD regions:** The Petroleum Administration for Defense Districts group the 50 States and the District of
Columbia into five regions: East Coast (PADD 1), Midwest (PADD 2), Gulf Coast (PADD 3), Rocky Mountain (PADD 4) and
West Coast (PADD 5).
"""
    )

with st.expander("Jump to a view"):
    # View 4 is shown as one numbered entry with its two views (4.1 and 4.2) below it.
    entries = []
    for label, title in zip(VIEW_LABELS, VIEW_TITLES):
        link = f"[{title}](#view-{label.replace('.', '-')})"
        if label == "4.1":
            entries.append("4. Regional distillate and jet fuel stocks")
            entries.append(f"    - 4.1. {link}")
        elif label == "4.2":
            entries.append(f"    - 4.2. {link}")
        else:
            entries.append(f"{label}. {link}")
    st.markdown("\n".join(entries) + "\n- [Data, methods and limitations](#data-methods)")

render_headline(stocks, buffer)

with st.container(key="stocks_vs_range", border=True):
    render_stock_range(stocks)

with st.container(key="crude_buffer", border=True):
    render_crude_buffer(buffer)

with st.container(key="stock_position_price", border=True):
    render_stock_price(stocks)

with st.container(key="regional_stocks", border=True):
    render_regional(regional)

with st.container(key="regional_barrels", border=True):
    render_regional_barrels(regional)

n_series = len(set(stocks["series_id"]) | set(buffer["series_id"]) | set(regional["series_id"]))
short_weeks = int((weeks["brent_trading_days"] < 5).sum())
fewest = int(weeks["brent_trading_days"].min())
series_counts = pd.DataFrame({
    "Dataset": ["Fuel and crude oil stocks with weekly prices", "Commercial crude oil and SPR", "Regional stocks"],
    "Series": [stocks["series_id"].nunique(), buffer["series_id"].nunique(), regional["series_id"].nunique()],
    "Weeks per series": [stocks.groupby("series_id").size().min(), buffer.groupby("series_id").size().min(),
                         regional.groupby("series_id").size().min()],
    "Records": [len(stocks), len(buffer), len(regional)],
    "Missing values": [int(stocks.isna().sum().sum()), int(buffer.isna().sum().sum()), int(regional.isna().sum().sum())],
})

st.subheader("Data, methods and limitations", anchor="data-methods")
st.caption("Select a heading below to open or close its section.")

with st.expander("**Source**"):
    st.markdown(
        f"""
The U.S. Energy Information Administration (EIA) publishes the weekly stocks of crude oil and petroleum products
from its weekly supply surveys (Forms EIA-800 to EIA-803 and EIA-809), and it publishes daily spot prices that
Refinitiv, an LSEG business, compiles. The analyst downloaded both datasets from the EIA API v2 on 3 October 2026,
and the dashboard uses the following two sources:

- **{SOURCES['eia_wstk']}:** {PUBLISHER}, [api.eia.gov/v2/petroleum/stoc/wstk](https://api.eia.gov/v2/petroleum/stoc/wstk/)
- **{SOURCES['eia_spot']}:** {PUBLISHER}, [api.eia.gov/v2/petroleum/pri/spt](https://api.eia.gov/v2/petroleum/pri/spt/)

EIA states that its data are in the public domain and asks users to cite EIA as the source. EIA also notes that
content contributed or licensed by private companies may carry copyright, and for this reason the dashboard stores
only weekly means of the spot prices and leaves out the daily prices. The definitions in this dashboard follow the EIA
pages [Table Definitions, Sources, and Explanatory Notes for stocks](https://www.eia.gov/dnav/pet/TblDefs/pet_stoc_wstk_tbldef2.asp)
and [for spot prices](https://www.eia.gov/dnav/pet/tbldefs/pet_pri_spt_tbldef2.asp).
"""
    )
    st.table(series_counts)

with st.expander("**Methods**"):
    st.markdown("#### Units and weeks")
    st.markdown(
        """
- **Units:** EIA reports stocks in thousand barrels, and the pipeline divides every value by 1,000, so the dashboard
  shows million barrels. Prices stay in \\$ per barrel.
- **Weeks:** Every observation carries the date of the Friday that ends the EIA survey week, and the pipeline
  checks that every date is a Friday.
- **Weekly prices:** The weekly price equals the unweighted mean of the daily spot prices from Saturday to Friday,
  which follows the method that EIA uses for its own weekly averages, and the pipeline keeps the number of trading
  days in each week.
"""
    )
    st.markdown("#### Measures")
    st.markdown(
        f"""
- **Reference range:** For each series and each week of the year, the pipeline takes the lowest value, the mean and
  the highest value of {REFERENCE_YEARS[0]} to {REFERENCE_YEARS[1]}. The week of the year follows the ISO calendar,
  and the single week 53 in the window (1 January 2021) counts as week 52.
- **Difference from the mean:** The measure equals the stock divided by the reference mean of the same week, minus
  one, multiplied by 100, so a value of -10 means that the stock lay 10% below the mean.
- **Position:** A week counts as below the range when the stock lies below the reference lowest value, and above
  the range when the stock lies above the reference highest value.
- **Event periods:** Each event covers the weeks whose Friday lies between its first day and its last day (the latest
  week for an event that continues), and the change of a stock equals its value in the last week minus its value in
  the week before the first week. Because the events overlap, the reserve view also splits the weeks into separate
  periods, so the changes of those periods add up.
- **Raw weekly values:** The views compare each week's stock with the reference range without smoothing. A 4-week
  moving average against the same range flags many more weeks (for distillate fuel oil, 48 weeks below the range
  instead of 18), because the range itself is built from raw weeks, so the dashboard keeps the raw values.
- **Rank correlation:** Spearman rank correlations measure the association between the stock position and the
  weekly mean Brent and WTI prices, and the strength labels follow the table in the stock and price view. That view also groups the
  weeks into seven bands by the size of the difference from the mean and compares the mean Brent and WTI prices of
  the bands.
- **Regional views:** The two regional views compare each PADD region with its own range for the same week, using
  the same method as the national stocks. The heatmap shows the difference in %, so a small region and a large region
  weigh the same, and the barrel chart shows the stock in million barrels, so the size of a gap is visible. The five regions add up
  to the national total in every week.
"""
    )
    st.markdown("#### Validation")
    st.markdown(
        """
The pipeline stops with an error when a column is missing, a key (date and series) repeats, a date lies outside the
window or falls on a day other than Friday, a series lacks a week, a stock lies outside its plausible range, a price lies outside its
plausible range, commercial crude oil plus the reserve differs from total crude oil stocks by more than 0.01 million
barrels, or the five regions differ from the national total by more than 0.05 million barrels.
"""
    )

with st.expander("**Limitations**"):
    st.markdown("#### Scope and interpretation")
    st.markdown(
        """
- **United States only:** The data describe the United States and its five PADD regions, so the stocks of other
  countries lie outside the evidence.
- **Association in time:** The relationships shown are associations in time, and supply shocks, demand, interest
  rates, the US dollar and policy can move stocks and prices together.
- **Stock levels without demand:** The data hold stock levels only, so the number of days of use a stock covers
  lies outside what the dashboard can measure.
- **Event dates:** The dates follow official announcements and news reports, and a market can react before the
  first date or after the last date. The two conflicts continue, so their windows end with the latest week of the
  data.
- **Reserve policy:** The Strategic Petroleum Reserve changes through government decisions such as sales, exchanges
  and refills, so a change in the reserve reflects policy as well as market need.
- **Regions:** Each PADD covers several states, and pipelines and ships move fuel between regions, so a low regional
  stock is a signal to check local supply rather than proof of a shortage.
"""
    )
    st.markdown("#### Measurement")
    st.markdown(
        """
- **Survey estimates:** The weekly stocks are estimates from EIA surveys, and EIA later revises them in its monthly
  data, so a single week deserves caution.
- **Short reference period:** The reference range rests on seven years that include the shocks of 2020 and 2022.
  The weeks of 2019 to 2025 are also part of their own range, so only 2026 can fall clearly outside it.
- **Neighbouring weeks:** Weekly values depend on each other, so a rank correlation overstates how much evidence the
  weeks give, and the dashboard reports point estimates without a confidence interval.
- **Weekly mean prices:** The weekly mean hides single days, such as the negative West Texas Intermediate
  settlement on 2020-04-20, and weeks with market holidays rest on fewer trading days.
- **Crude oil prices only:** The price side contains crude oil spot prices only, without product or futures prices.
"""
    )

with st.expander("**Missing observations**"):
    st.markdown(
        f"""
All {n_series} stock series in the three datasets cover every week between {first} and {latest}, and every week
has a weekly mean Brent and West Texas Intermediate price. In {short_weeks} of the {len(weeks)} weeks, the Brent
mean rests on fewer than five trading days because of market holidays, with at least {fewest} trading days in every
week.

The pipeline leaves the weeks as they are and never fills a missing day. The table under Source counts the records
and missing values of each dataset.
"""
    )
