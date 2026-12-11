# Data dictionary: Energy transition and the digital/AI build-out, 2015-2024

## Purpose

- **Title:** Energy transition and the digital/AI build-out, 2015-2024
- **Subject:** `world_development_indicators`
- **Question:** Since the 2015 Paris Agreement, have countries that reduced coal's share in electricity generation while increasing overall power consumption experienced faster growth in digital capacity, and which transformation typically occurs first: energy or digital?
- **Audience:** National energy-system planners (energy ministries, regulators and system-operator strategy teams) deciding how to supply electricity for digital and data-centre growth.
- **Entry point:** `app.py`
- **Sample-mode variable:** `DASHBOARD_SAMPLE_MODE`

## Sources

### `wdi_bulk`

- **Publisher:** World Bank
- **Title:** World Development Indicators (WDI)
- **URL:** https://databank.worldbank.org/data/download/WDI_CSV.zip
- **Licence:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Retrieved:** 2026-09-29
- **Status:** snapshot
- **Cadence:** The database is updated several times a year. Annual observations are revised between releases.
- **Notes:** The submitted snapshot was built from the WDI bulk CSV release (`WDICSV.csv` and `WDICountry.csv`, data files dated July 2026) downloaded on 2026-09-29. It is restricted to 217 economies, six indicators and 2015-2024. The live pipeline can refresh the same indicators from https://api.worldbank.org/v2 with `python -m wdi_src.data --acquire`.

## Datasets

### `panel`

- **Source:** `wdi_bulk`
- **Sample file:** `data/sample.csv`
- **Processed file:** `data/processed.csv`
- **Format:** csv
- **Primary key:** `date`, `country_code`
- **Minimum rows:** 1000
- **Latest observation:** 2024-12-31
- **Date column:** `date`

| Column | Type | Role | Nullable | Allowed values or range | Unit |
|---|---|---|---|---|---|
| `date` | date | time | No | 2015-12-31 to 2024-12-31 | |
| `year` | integer | time | No | 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024 | |
| `country_code` | string | identifier | No | | |
| `country` | string | geography | No | | |
| `region` | string | dimension | No | East Asia & Pacific, Europe & Central Asia, Latin America & Caribbean, Middle East & North Africa, North America, South Asia, Sub-Saharan Africa | |
| `income_group` | string | dimension | No | Low income, Lower middle income, Upper middle income, High income, Not classified | |
| `coal_share_pct` | number | measure | Yes | 0 to 100 | Percentage of total electricity production |
| `electricity_kwh_per_capita` | number | measure | Yes | 0 to 100000 | Kilowatt-hours per person (per capita) |
| `ict_service_exports_pct` | number | measure | Yes | 0 to 100 | Percentage of total service exports (balance of payments basis) |
| `secure_servers_per_million` | number | measure | Yes | 0 to 10000000 | Secure servers per one million people |
| `internet_users_pct` | number | measure | Yes | 0 to 100 | Percentage of the population |
| `gdp_per_capita_ppp` | number | measure | Yes | 0 to 300000 | Constant 2021 international dollars (purchasing power parity) |

## Processing

- **Acquisition:** A script, `wdi_src/data.py`, acquires and transforms the data.
- **Transform:** The command `python -m wdi_src.data`, run from this folder with `DASHBOARD_SAMPLE_MODE=1`, reads `data/sample.csv`, validates it and writes `data/processed.csv`.
- **Live refresh:** With `DASHBOARD_SAMPLE_MODE` unset, `python -m wdi_src.data --acquire` downloads the indicators from the World Bank API. The README lists the other pipeline options.
