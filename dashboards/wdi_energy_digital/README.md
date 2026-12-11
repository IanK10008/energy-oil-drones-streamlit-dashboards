# Energy transition and the digital/AI build-out, 2015-2024

**Repository note:** This folder holds the `wdi_energy_digital` page of the multipage app. The environment, the dependencies and the Streamlit settings sit at the repository root, and the root README explains how to install and run the app. The data dictionary is in `DATA_DICTIONARY.md`, and the original working notebooks and notes are in `supplemental/`.

**Subject:** World Development Indicators (`world_development_indicators`)

**Question:** Since the 2015 Paris Agreement, have countries that reduced coal's share in electricity generation while increasing overall power consumption experienced faster growth in digital capacity, and which transformation typically occurs first: energy or digital?

**Audience:** National energy-system planners (energy ministries, regulators and system-operator strategy teams) deciding how to supply electricity for digital and data-centre growth.

Python **3.11** is required. Direct dependencies are pinned in `requirements.txt` at the repository root (numpy 2.4.6, pandas 3.0.5, plotly 7.1.0, streamlit 1.63.0).

## What the dashboard shows

| View (container key) | FT chart type | What it answers | Controls |
|---|---|---|---|
| `transition_vs_digital` | Correlation (scatter + metrics) | Did countries that moved further on energy in 2015-2021 grow digital capacity faster in the AI era, 2021-2024? | Energy measure, digital measure, region filter |
| `ai_era_trends` | Change over time (indexed lines + table) | Did the AI-era rise differ between countries that cut, kept or raised coal power? | Digital measure, year range |
| `readiness_map` | Spatial (choropleth + top-10 table) | Where are countries strong on energy and digital readiness now? | Map indicator, map year |
| `lead_lag_check` | Magnitude (grouped bars + table) | Does energy change tend to come before digital change, or the other way round? | Energy measure, income control |

Every view shows its unit, the source title and publisher, the indicator names and codes it uses (the original source organisations are listed in the data section at the bottom of the page), `Latest observation: 2024-12-31`, and a **Download filtered data (CSV)** button. The unit, source and latest observation appear as small text below each view's outputs.

## Run the app

The app runs from the repository root with one environment (see the root README):

```powershell
python -m streamlit run app.py
```

This page can also run on its own. Starting from the repository root, with the root environment active:

```powershell
cd dashboards/wdi_energy_digital
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m streamlit run app.py
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m streamlit run app.py`. A standalone run does not read the root `.streamlit/config.toml`, so the energy map then loads its world outlines from the internet. Add `--browser.gatherUsageStats false` to turn off usage statistics.

## Pipeline (`wdi_src/data.py`)

| Command | Mode | What it does |
|---|---|---|
| `python -m wdi_src.data` with `DASHBOARD_SAMPLE_MODE=1` | Offline (used by the course checker in the submitted version) | Reads `data/sample.csv`, validates it, writes `data/processed.csv` |
| `python -m wdi_src.data --acquire` | Live | Downloads the six indicators (2015-2024) and the country list from `https://api.worldbank.org/v2` into `data/raw/` (60-second timeouts, clear error messages) |
| `python -m wdi_src.data --from-bulk <folder>` | Live | Builds `data/raw/` from a local WDI bulk download containing `WDICSV.csv` and `WDICountry.csv` |
| `python -m wdi_src.data` (sample mode unset) | Live | Transforms `data/raw/` into `data/processed.csv` and validates it |
| `python -m wdi_src.data --update-sample` | Live | As above, then copies the validated panel to `data/sample.csv` |
| `python -m wdi_src.data --validate` | Either | Validates `data/processed.csv` only |

Unset the variable before live commands (`Remove-Item Env:DASHBOARD_SAMPLE_MODE` in PowerShell, `unset DASHBOARD_SAMPLE_MODE` in bash).

The submitted snapshot was built with `--from-bulk` from the WDI bulk CSV release (`WDI_CSV.zip` from `https://databank.worldbank.org/data/download/WDI_CSV.zip`, data files dated July 2026, downloaded 29 September 2026), then `--update-sample`. Validation stops the pipeline on missing columns, duplicate keys, out-of-period dates, unknown regions or income groups, codes that are not three characters, or values outside each indicator's plausible range. It prints a warning when an indicator has very few reporters in 2024.

## Data

`data/sample.csv` is the full analysis panel: 217 economies x 2015-2024 = 2,170 rows (about 320 KB). It contains no personal information. Columns: `date`, `year`, `country_code`, `country`, `region`, `income_group` and six measures.

| Column | Indicator | Code | Unit | Original source |
|---|---|---|---|---|
| `coal_share_pct` | Electricity production from coal sources | EG.ELC.COAL.ZS | Percentage of total electricity production | International Energy Agency (IEA) |
| `electricity_kwh_per_capita` | Electric power consumption | EG.USE.ELEC.KH.PC | Kilowatt-hours per person (per capita) | International Energy Agency (IEA) |
| `ict_service_exports_pct` | ICT service exports | BX.GSR.CCIS.ZS | Percentage of total service exports (balance of payments basis) | International Monetary Fund (IMF) |
| `secure_servers_per_million` | Secure Internet servers | IT.NET.SECR.P6 | Secure servers per one million people | Netcraft; World Bank population estimates |
| `internet_users_pct` | Individuals using the Internet | IT.NET.USER.ZS | Percentage of the population | International Telecommunication Union (ITU) |
| `gdp_per_capita_ppp` | GDP per capita, PPP | NY.GDP.PCAP.PP.KD | Constant 2021 international dollars (purchasing power parity) | World Bank, International Comparison Program (ICP) |

### Missing observations

The panel has 217 economies and ten years, so each indicator has up to 2,170 possible values. Missing values are left empty and are never estimated. The tables below are also shown in the app's "Data, methods and limitations" section. Coal-share and electricity-use coverage falls sharply after 2021 and 2023 respectively, which is why the energy period ends in 2021. Values for 2025 are not used because few economies report them, and values for 2026 do not yet exist.

**Economies missing a value, by indicator and year (out of 217 economies)**

| Indicator | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|---|---|---|---|---|---|
| Electricity production from coal sources | 8 | 9 | 9 | 9 | 9 | 9 | 9 | 133 | 130 | 184 |
| Electric power consumption | 68 | 68 | 68 | 68 | 68 | 68 | 68 | 68 | 69 | 176 |
| ICT service exports | 38 | 38 | 41 | 41 | 39 | 40 | 42 | 44 | 45 | 59 |
| Secure Internet servers | 5 | 3 | 3 | 4 | 5 | 3 | 2 | 2 | 2 | 2 |
| Individuals using the Internet | 16 | 14 | 17 | 35 | 28 | 33 | 37 | 35 | 36 | 35 |
| GDP per capita, PPP | 18 | 18 | 18 | 18 | 18 | 18 | 18 | 18 | 20 | 22 |

**Totals across all ten years (2,170 possible values for each indicator)**

| Indicator | Values present | Values missing | Share missing |
|---|---|---|---|
| Electricity production from coal sources | 1,661 | 509 | 23% |
| Electric power consumption | 1,381 | 789 | 36% |
| ICT service exports | 1,743 | 427 | 20% |
| Secure Internet servers | 2,139 | 31 | 1% |
| Individuals using the Internet | 1,884 | 286 | 13% |
| GDP per capita, PPP | 1,984 | 186 | 9% |

## Methods and limitations

* Energy changes use 2015-2021, the widest window with near-complete coal coverage; digital changes use 2021-2024, the AI era. The lead-lag view compares the same three-year windows in both orders (2015-18 then 2018-21).
* Correlations are Spearman rank correlations; the optional income control is a partial correlation on the rank of log GDP per capita (PPP) in 2015.
* The data are national, annual figures: they give country-level context for energy-system planning, not grid- or site-level demand, which needs local load and capacity data.
* Results are associations. Timing is consistent with, but does not prove, cause and effect. Coal share can fall because of fuel switching to gas. ICT exports are inflated in a few hubs. COVID-19 affected 2020-2021.

## Tests

With the root environment active (pytest is installed with `python -m pip install pytest==9.1.1`), run the tests of this dashboard from this folder:

```powershell
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m pytest -q
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m pytest -q`. Expected result: `6 passed`. The tests of the whole app run with the same command from the repository root.
