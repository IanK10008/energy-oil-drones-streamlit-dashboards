from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

from wdi_src.data import read_panel, tidy
from wdi_src.views import (
    render_ai_era_trends,
    render_lead_lag,
    render_readiness_map,
    render_transition_vs_digital,
    VIEW_TITLES,
)


ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "data" / "sample.csv"
PROCESSED = ROOT / "data" / "processed.csv"

QUESTION = (
    "Since the 2015 Paris Agreement, have countries that reduced coal's share in electricity generation "
    "while increasing overall power consumption experienced faster growth in digital capacity, and which "
    "transformation typically occurs first: energy or digital?"
)
AUDIENCE = (
    "National energy-system planners (energy ministries, regulators and system-operator strategy teams) "
    "deciding how to supply electricity for digital and data-centre growth"
)


@st.cache_data(show_spinner=False)
def load_data(path: str) -> pd.DataFrame:
    return tidy(read_panel(Path(path)))


def data_path() -> Path:
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"
    if sample_mode or not PROCESSED.exists():
        return SAMPLE
    return PROCESSED


st.set_page_config(page_title="Energy transition and the digital/AI build-out", layout="wide")
st.title("Energy transition and the digital/AI build-out, 2015-2024")
st.markdown(f"**Question:** {QUESTION}")
st.markdown(f"**Audience:** {AUDIENCE}.")
st.markdown(
    """
**Data coverage**

- **Scope:** The dashboard covers 217 economies, with annual values for 2015 to 2024 from the World Bank's World
  Development Indicators, and the analysis uses the following six indicators:
    - Electricity production from coal sources (EG.ELC.COAL.ZS)
    - Electric power consumption (EG.USE.ELEC.KH.PC)
    - ICT service exports (BX.GSR.CCIS.ZS)
    - Secure Internet servers (IT.NET.SECR.P6)
    - Individuals using the Internet (IT.NET.USER.ZS)
    - GDP per capita, PPP (NY.GDP.PCAP.PP.KD)
- **Energy measures:** The coal share covers 208 economies up to 2021 and only 84, 87 and 33 economies in 2022, 2023
  and 2024, and electricity use covers 148 to 149 economies up to 2023 and only 41 in 2024, so the dataset contains
  much incomplete energy information after 2021.
- **Digital measures:** These reach 2024, and in 2024 ICT service exports cover 158 economies, secure Internet servers
  cover 215 economies and Internet users cover 182 economies.
- **Income:** GDP per capita, PPP covers 195 to 199 economies in every year, and the income control uses the value of
  2015.
- **Missing values:** The section [Data, methods and limitations](#data-methods) at the bottom of this page counts the
  missing values for every indicator and year.
"""
)
st.info(
    """
### How to read this dashboard

- **Energy side:** The energy change is measured over 2015 to 2021.
- **Digital side:** The digital change is measured from the end of 2021 to the end of 2024, which covers 2022 to
  2024, the years when generative-AI tools became widely used.
- **Associations and timing patterns:** The relationships shown here are associations and timing patterns, and each one
  leaves open whether a change in one area caused a change in the other.
"""
)
with st.expander("What does this question mean?"):
    st.markdown(
        """
**The 2015 starting point (Paris Agreement):** The Paris Agreement on climate change, adopted in December 2015,
marks the start of the period in which countries began reshaping their power systems. The question therefore asks
what happened to power systems after 2015 and whether digital capacity grew alongside. The dashboard has no policy
data, so it does not show that the agreement caused any change.

**The 2022 start of the AI era (ChatGPT):** The public launch of ChatGPT in November 2022 marks the start of
widespread generative-AI use and of the rapid growth in AI computing and data-centre investment. The digital change
is therefore measured from the end of 2021, the last year before the launch, to the end of 2024.

**Energy movers:** The term refers to countries that, between 2015 and 2021, cut the share of coal in electricity
production (in %) and increased electricity use per person (in %).

**Digital capacity:** The measure covers ICT service exports, secure Internet servers per million people and the
share of people who use the Internet, and the analysis takes the change in each between 2021 and 2024.

**The order of change (energy first or digital first):** The comparison covers the roughly 80 countries with data.

- If countries that changed their energy early tend to show digital gains later, energy moves first.
- If early digital gains tend to be followed by energy change, digital moves first.

This describes the general pattern and not every country. Both orders are compared over the same three-year
windows (2015 to 2018, then 2018 to 2021). The result is an association and a timing pattern, not proof of cause.
"""
    )

with st.expander("Jump to a view"):
    st.markdown("\n".join(f"{n}. [{title}](#view-{n})" for n, title in enumerate(VIEW_TITLES, start=1))
                + "\n- [Data, methods and limitations](#data-methods)")

data = load_data(str(data_path()))

with st.container(key="transition_vs_digital", border=True):
    render_transition_vs_digital(data)

with st.container(key="ai_era_trends", border=True):
    render_ai_era_trends(data)

with st.container(key="readiness_map", border=True):
    render_readiness_map(data)

with st.container(key="lead_lag_check", border=True):
    render_lead_lag(data)

INDICATOR_NAMES = {
    "coal_share_pct": "Electricity production from coal sources",
    "electricity_kwh_per_capita": "Electric power consumption",
    "ict_service_exports_pct": "ICT service exports",
    "secure_servers_per_million": "Secure Internet servers",
    "internet_users_pct": "Individuals using the Internet",
    "gdp_per_capita_ppp": "GDP per capita, PPP",
}


def missing_tables(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Count the economies without a reported value, by indicator and year, and in total."""
    economies = panel["country_code"].nunique()
    years = sorted(panel["year"].unique())
    reported = panel.groupby("year")[list(INDICATOR_NAMES)].count().reindex(years).T
    missing = economies - reported
    by_year = missing.copy()
    by_year.columns = [str(year) for year in years]
    by_year.index = [INDICATOR_NAMES[c] for c in by_year.index]
    by_year.index.name = "Indicator"
    possible = economies * len(years)
    present = reported.sum(axis=1)
    totals = pd.DataFrame({
        "Values present": [f"{int(v):,}" for v in present],
        "Values missing": [f"{int(possible - v):,}" for v in present],
        "Share missing": [f"{(possible - v) / possible:.0%}" for v in present],
    }, index=[INDICATOR_NAMES[c] for c in reported.index])
    totals.index.name = "Indicator"
    return by_year, totals, possible


by_year, totals, possible = missing_tables(data)
economies = data["country_code"].nunique()
zero_coal = int((data.loc[data["year"] == 2021, "coal_share_pct"] == 0).sum())

st.subheader("Data, methods and limitations", anchor="data-methods")
st.caption("Select a heading below to open or close its section.")

with st.expander("**Source**"):
    st.markdown(
        """
The World Bank compiles the World Development Indicators (WDI) as a collection of internationally comparable
development statistics, and this dashboard uses data from that collection. The data come from the WDI bulk download
in comma-separated-values format (the data files carry the date July 2026, and the analyst downloaded them on 29
September 2026). The World Bank releases the download under the Creative Commons Attribution 4.0 International licence
(CC BY 4.0). The dashboard uses only individual economies, so no regional or income-group aggregate from the World
Bank appears in any chart, table or download.

The table below lists the six indicators with the unit in which the data store each indicator and the organisation
that originally produced it. The descriptions after the table summarise the definitions in the WDI series metadata
file (WDISeries.csv) from the same release.
"""
    )
    st.markdown(
        """
| Indicator | Code | Unit | Original source |
|---|---|---|---|
| Electricity production from coal sources | EG.ELC.COAL.ZS | Percentage of total electricity production | International Energy Agency (IEA), Energy Statistics Data Browser |
| Electric power consumption | EG.USE.ELEC.KH.PC | Kilowatt-hours per person (per capita) | International Energy Agency (IEA), Energy Statistics Data Browser |
| ICT service exports | BX.GSR.CCIS.ZS | Percentage of total service exports (balance of payments basis) | International Monetary Fund (IMF), Balance of Payments Statistics Yearbook and data files |
| Secure Internet servers | IT.NET.SECR.P6 | Secure servers per one million people | Netcraft, Secure Server Survey; World Bank population estimates |
| Individuals using the Internet | IT.NET.USER.ZS | Percentage of the population | International Telecommunication Union (ITU), World Telecommunication/ICT Indicators Database |
| GDP per capita, PPP | NY.GDP.PCAP.PP.KD | Constant 2021 international dollars (purchasing power parity) | World Bank, International Comparison Program (ICP) |
"""
    )
    st.markdown("#### Indicator descriptions")
    st.markdown(
        """
- **Electricity production from coal sources (EG.ELC.COAL.ZS):** This indicator measures the share of total
  electricity production that power plants generate from coal. Coal covers hard coal, lignite and brown coal as well as
  derived fuels such as coke oven coke and blast furnace gas, and the category also includes peat.
- **Electric power consumption (EG.USE.ELEC.KH.PC):** This indicator measures the output of power plants and combined
  heat and power plants after the subtraction of transmission, distribution and transformation losses and of the
  electricity that the plants use themselves, and the indicator divides this output by the population.
- **ICT service exports (BX.GSR.CCIS.ZS):** This indicator measures the value of exports of computer and
  communications services (telecommunications, postal and courier services) and of information services (computer data
  and news-related service transactions) as a share of all service exports.
- **Secure Internet servers (IT.NET.SECR.P6):** This indicator counts the distinct, publicly trusted TLS/SSL
  certificates that the Netcraft Secure Server Survey finds in each country of hosting, per one million people.
- **Individuals using the Internet (IT.NET.USER.ZS):** This indicator measures the share of the population who have
  used the Internet from any location in the last three months, through a computer, mobile phone, personal digital
  assistant, games machine or digital television.
- **GDP per capita, PPP (NY.GDP.PCAP.PP.KD):** This indicator measures gross domestic product per person. The
  World Bank converts it with purchasing power parities into constant international dollars with 2021 as the reference
  year, so that analysts can compare incomes across countries and over time.
"""
    )

with st.expander("**Methods**"):
    st.markdown("#### Period of analysis")
    st.markdown(
        """
The analysis measures change between endpoint years, and a country enters a comparison only when it reports a value in
both the first year and the last year of the period. The energy period runs from 2015 to 2021, the widest period with
nearly complete coal data. The digital period runs from the end of 2021 to the end of 2024, which covers 2022, 2023 and
2024, the years in which people adopted generative-AI tools widely.
"""
    )
    st.markdown("#### Measures of change")
    st.markdown(
        """
- **Coal-share reduction:** The measure equals the coal share in the first year minus the coal share in the last year,
  in %, so a positive value means that the share of coal in electricity production fell. The analysis
  excludes countries that report no coal-fired generation in both years, because those countries have no coal share to
  reduce.
- **Electricity consumption:** The measure equals the percentage change in consumption per person between the first
  year and the last year of the period.
- **ICT service exports and Internet use:** The measure equals the difference in % between the first
  year and the last year of the period.
- **Secure Internet servers:** The measure equals the change in the base-10 logarithm of servers per million people,
  because the values span several orders of magnitude and a proportional comparison carries more meaning than an
  absolute one.
- **Energy-transition groups:** The analysis subtracts the coal share in 2015 from the coal share in 2021 for every
  economy, where the unit of the difference is the % of electricity production, so the value describes the gap between two shares. An economy joins the
  group that cut the coal share by 5 points or more, the group with a change within 5 points, or the group that raised
  the coal share by 5 points or more, and two further groups hold the economies with a coal share of 0 in both years
  (no coal power) and the economies that lack a coal share in one of the two years (no coal data).
"""
    )
    st.markdown("#### Statistical methods")
    st.markdown(
        """
- **Rank correlation:** Spearman rank correlations measure each association. They compare the order of countries
  instead of absolute values, so extreme observations affect them less.
- **Income control:** The income control produces a partial rank correlation that removes the linear effect of the rank
  of the logarithm of GDP per capita (PPP) in 2015.
- **Lead-lag comparison:** The comparison applies the same measures to two consecutive three-year windows (2015 to 2018
  and 2018 to 2021), once with the energy change first and once with the digital change first, so that the analysis
  judges both orders on equal terms, and a third comparison links the energy change of 2015 to 2021 with the digital
  change of 2021 to 2024. The dashboard treats a difference below about 0.2 between the first two correlations as
  lying within the sampling uncertainty, which is a rule of thumb and not a statistical test.
- **Group medians and index:** For each group and year, the analysis takes the median value of the selected digital
  measure across the economies of the group and divides it by the median of the first year shown, multiplied by 100.
  The ranking chart orders the groups with at least five economies by this median index in every year.
- **Readiness percentile:** The percentile ranks each economy against the other economies that report the same
  indicator in the same year, from 0 for the lowest value to 100 for the highest value, and the ranking reverses for
  the coal share because a lower share counts as stronger readiness. The ranking movement table compares the first
  year and the last year of the Play bar.
- **Equal weight:** The analysis does not weight group medians, group counts or correlations, so each economy
  contributes equally regardless of size.
"""
    )

with st.expander("**Limitations**"):
    st.markdown("#### Scope and interpretation")
    st.markdown(
        """
- **National annual scope:** The data consist of national figures that agencies report once a year, so they give
  country-level context for energy-system planning but cannot describe demand or supply at the level of a grid, a
  region or a site, which requires local load and capacity data.
- **Association and time patterns:** The relationships shown are associations and time patterns. Whether a change in
  one area caused a change in the other stays open, because income, economic growth and public policy may influence
  both.
- **Small samples:** Each correlation rests on about 80 to 150 economies, and the dashboard reports no confidence
  interval or significance test, so the reader cannot verify directly how reliable a small difference between two
  correlations is.
- **Groups and rankings:** The energy-transition groups depend on the threshold of 5%, groups with few
  economies give less reliable medians, and the ranking shows the order of the groups and not the size of the gaps.
"""
    )
    st.markdown("#### Measurement")
    st.markdown(
        """
- **Fuel substitution:** The share of coal in electricity production can fall because producers switch to natural gas
  and not only because they adopt renewable sources, so a lower coal share alone does not prove a transition to clean
  energy.
- **ICT service exports:** A few economies, where multinational companies record their service transactions, inflate
  the indicator, and it measures the value of exports and not the size of domestic digital infrastructure.
- **Secure Internet servers:** The counts depend on the country that hosts the certificates and not on the location of
  the users, so they reflect decisions on server location as well as national digital capacity.
- **Relative percentile:** The readiness percentile compares an economy only with the economies that report in the same
  year, so the percentile can change because other economies enter or leave the data and not because the value of the
  economy changed.
- **Map boundaries:** The world outlines are too coarse to draw some small economies, so round markers show their
  approximate locations and carry no information about area.
"""
    )
    st.markdown("#### Time period and classification")
    st.markdown(
        """
- **COVID-19 pandemic:** The pandemic disrupted 2020 and 2021, which fall inside the energy period and form the
  baseline of the digital period, so some measured changes may reflect temporary effects.
- **Classification:** Regions and income groups follow the World Bank classification in this WDI release and stay fixed
  across years, even if the income group of an economy changed during the period.
- **Latest years:** The analysis does not use values for 2025, because very few economies report them yet, and values
  for 2026 do not exist yet.
- **Short windows:** The lead-lag comparison uses windows of three years, which are short for changes of the energy
  supply.
"""
    )

with st.expander("**Missing observations**"):
    coal = "Electricity production from coal sources"
    st.markdown(
        f"""
The panel contains {economies} economies and ten years (2015 to 2024), so each indicator has up to {possible:,}
possible values. The analysis leaves missing values empty and never estimates or fills them, so every comparison uses
only the economies that report the indicators concerned. Coverage of the energy indicators falls sharply in the last
years: {economies - int(by_year.loc[coal, "2021"])} economies report coal-share data for 2021, but only
{economies - int(by_year.loc[coal, "2022"])} report it for 2022 and {economies - int(by_year.loc[coal, "2024"])} for
2024, which is why the energy period ends in 2021. In addition, {zero_coal} of the economies with coal data for 2021
report no coal-fired generation at all (a share of exactly 0%). The tables below count these economies as present, but
the analysis cannot use them to measure a reduction in coal share.
"""
    )
    st.markdown("**Economies missing a value, by indicator and year (out of " + str(economies) + " economies)**")
    st.table(by_year)
    st.markdown("**Totals across all ten years (" + f"{possible:,}" + " possible values for each indicator)**")
    st.table(totals)
