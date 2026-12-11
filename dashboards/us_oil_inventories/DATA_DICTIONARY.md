# Data dictionary: United States oil inventories as a shock absorber, 2019-2026

This dictionary describes the sources, datasets, columns and processing of the `us_oil_inventories` dashboard.

## Purpose

- **Title:** United States oil inventories as a shock absorber, 2019-2026
- **Question:** How did United States commercial crude oil, gasoline, distillate fuel oil, jet fuel and Strategic Petroleum Reserve stocks move around the 2020 COVID-19 demand collapse, the 2022 Russia-Ukraine war and the 2026 US-Iran conflict, and how much of that buffer remained by September 2026 compared with the 2019-2025 range?
- **Audience:** Fuel procurement and supply-risk managers at large United States fuel buyers, such as airlines, trucking companies and freight fleets, who decide whether to buy forward, hold their own stocks or rely on suppliers.

## Sources

### `eia_wstk`

- **Publisher:** U.S. Energy Information Administration (EIA)
- **Title:** Weekly Stocks of Crude Oil and Petroleum Products (EIA API v2, petroleum/stoc/wstk)
- **URL:** https://api.eia.gov/v2/petroleum/stoc/wstk/
- **Licence:** Public domain (U.S. government data). EIA asks users to cite EIA as the source. EIA notes that content contributed or licensed by private companies may carry copyright.
- **Retrieved:** 2026-10-03
- **Status:** Snapshot
- **Cadence:** Weekly (normally released on Wednesday for the week ending the previous Friday), and history revised in the monthly data.
- **Coverage:** Submitted snapshot of 17 weekly series from 2019-01-04 to 2026-09-25. It was built from the EIA API v2 extract retrieved on 2026-10-03 by the acquisition notebooks.
- **Definitions:** https://www.eia.gov/dnav/pet/TblDefs/pet_stoc_wstk_tbldef2.asp

### `eia_spot`

- **Publisher:** U.S. Energy Information Administration (EIA)
- **Title:** Spot Prices for Crude Oil and Petroleum Products (EIA API v2, petroleum/pri/spt)
- **URL:** https://api.eia.gov/v2/petroleum/pri/spt/
- **Licence:** Public domain (U.S. government data). EIA asks users to cite EIA as the source. EIA notes that content contributed or licensed by private companies may carry copyright.
- **Retrieved:** 2026-10-03
- **Status:** Snapshot
- **Cadence:** Daily trading-day prices, published weekly.
- **Coverage:** Daily Brent (`RBRTE`) and WTI (`RWTC`) spot prices compiled by Refinitiv, an LSEG business, and published by EIA. Only weekly means (Saturday to Friday) are stored in the dashboard data.
- **Definitions:** https://www.eia.gov/dnav/pet/tbldefs/pet_pri_spt_tbldef2.asp

## Datasets

All three datasets are CSV files with the date column `date` and the primary key (`date`, `series_id`). The latest observation in each is 2026-09-25.

| Dataset | Sources | Sample file | Processed file | Format | Primary key | Minimum rows | Rows in the submitted file | Latest observation | Date column |
|---|---|---|---|---|---|---|---|---|---|
| `product_stocks` | `eia_wstk`, `eia_spot` | `data/product_stocks_sample.csv` | `data/product_stocks.csv` | csv | `date`, `series_id` | 2000 | 2,020 | 2026-09-25 | `date` |
| `crude_buffer` | `eia_wstk` | `data/crude_buffer_sample.csv` | `data/crude_buffer.csv` | csv | `date`, `series_id` | 800 | 808 | 2026-09-25 | `date` |
| `regional_stocks` | `eia_wstk` | `data/regional_stocks_sample.csv` | `data/regional_stocks.csv` | csv | `date`, `series_id` | 4000 | 4,040 | 2026-09-25 | `date` |

No column in any dataset is nullable.

### `product_stocks` columns

| Column | Type | Role | Nullable | Allowed values or range | Unit |
|---|---|---|---|---|---|
| `date` | date | time | no | 2019-01-04 to 2026-09-25 | |
| `year` | integer | time | no | 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026 | |
| `week_of_year` | integer | time | no | 1 to 52 | |
| `series_id` | string | identifier | no | `WDISTUS1`, `WKJSTUS1`, `WGTSTUS1`, `WCESTUS1`, `W_EPC0_SAX_YCUOK_MBBL` | |
| `product` | string | dimension | no | Distillate fuel oil, Kerosene-type jet fuel, Total gasoline, Commercial crude oil, Cushing crude oil | |
| `stock_mbbl` | number | measure | no | 1 to 700 | million barrels |
| `ref_min_mbbl` | number | measure | no | 0 to 700 | million barrels |
| `ref_mean_mbbl` | number | measure | no | 0 to 700 | million barrels |
| `ref_max_mbbl` | number | measure | no | 0 to 700 | million barrels |
| `deviation_pct` | number | measure | no | -90 to 200 | % difference from the 2019-2025 mean for the same week |
| `position` | string | dimension | no | Below the 2019-2025 range, Within the 2019-2025 range, Above the 2019-2025 range | |
| `brent_usd_bbl` | number | measure | no | 0 to 250 | $ per barrel (weekly mean of daily spot prices) |
| `wti_usd_bbl` | number | measure | no | -50 to 250 | $ per barrel (weekly mean of daily spot prices) |
| `brent_trading_days` | integer | measure | no | 1 to 5 | trading days in the week |
| `period` | string | dimension | no | Before COVID-19, COVID-19, COVID-19 and Russia-Ukraine war, Russia-Ukraine war, Russia-Ukraine war and US-Iran conflict | |

### `crude_buffer` columns

| Column | Type | Role | Nullable | Allowed values or range | Unit |
|---|---|---|---|---|---|
| `date` | date | time | no | 2019-01-04 to 2026-09-25 | |
| `year` | integer | time | no | 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026 | |
| `series_id` | string | identifier | no | `WCESTUS1`, `WCSSTUS1` | |
| `stock_type` | string | dimension | no | Commercial crude oil, Strategic Petroleum Reserve | |
| `stock_mbbl` | number | measure | no | 100 to 800 | million barrels |
| `period` | string | dimension | no | Before COVID-19, COVID-19, COVID-19 and Russia-Ukraine war, Russia-Ukraine war, Russia-Ukraine war and US-Iran conflict | |

### `regional_stocks` columns

| Column | Type | Role | Nullable | Allowed values or range | Unit |
|---|---|---|---|---|---|
| `date` | date | time | no | 2019-01-04 to 2026-09-25 | |
| `year` | integer | time | no | 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026 | |
| `week_of_year` | integer | time | no | 1 to 52 | |
| `series_id` | string | identifier | no | `WDISTP11`, `WDISTP21`, `WDISTP31`, `WDISTP41`, `WDISTP51`, `WKJSTP11`, `WKJSTP21`, `WKJSTP31`, `WKJSTP41`, `WKJSTP51` | |
| `product` | string | dimension | no | Distillate fuel oil, Kerosene-type jet fuel | |
| `region` | string | geography | no | PADD 1 East Coast, PADD 2 Midwest, PADD 3 Gulf Coast, PADD 4 Rocky Mountain, PADD 5 West Coast | |
| `stock_mbbl` | number | measure | no | 0.1 to 100 | million barrels |
| `ref_min_mbbl` | number | measure | no | 0 to 100 | million barrels |
| `ref_mean_mbbl` | number | measure | no | 0 to 100 | million barrels |
| `ref_max_mbbl` | number | measure | no | 0 to 100 | million barrels |
| `deviation_pct` | number | measure | no | -90 to 200 | % difference from the 2019-2025 mean for the same week |
| `position` | string | dimension | no | Below the 2019-2025 range, Within the 2019-2025 range, Above the 2019-2025 range | |
| `period` | string | dimension | no | Before COVID-19, COVID-19, COVID-19 and Russia-Ukraine war, Russia-Ukraine war, Russia-Ukraine war and US-Iran conflict | |

## Processing

The whole pipeline is in `oil_src/data.py`. All commands run from this dashboard folder.

- **Offline rebuild:** `python -m oil_src.data` with `DASHBOARD_SAMPLE_MODE=1` rebuilds the three processed files from the three sample files. It reads each sample and recomputes the derived columns. These are `year` and `period` for every dataset. For `product_stocks` and `regional_stocks` they also include `week_of_year`, the 2019-2025 reference range for the same series and week (`ref_min_mbbl`, `ref_mean_mbbl`, `ref_max_mbbl`), `deviation_pct` and `position`. It then fixes the column order and types, rounds numbers to nine decimals and sorts the rows by `date` and `series_id`. Finally it validates every dataset and writes the processed files.
- **Samples equal the processed files:** In this dashboard the sample files are copies of the processed files. The live command `python -m oil_src.data --update-sample` writes the validated processed files and then copies each one over its sample file. A rebuild from the samples therefore reproduces the processed files exactly. A rebuild in a scratch copy on 2026-12-10 produced byte-identical files.
- **Live transform:** With the sample mode unset, the pipeline reads the raw EIA extracts in `data/raw/`. It converts stocks from thousand barrels to million barrels and averages the daily Brent and WTI spot prices from Saturday to Friday, labelled with the Friday date. It also counts the Brent trading days in each week.
- **Live refresh:** `python -m oil_src.data --acquire` downloads the raw series from the EIA API v2. `python -m oil_src.data --from-notebook-data <folder>` builds the same raw files from the CSV extracts of the acquisition notebooks. The submitted snapshot was built the second way.
- **API key:** The `--acquire` mode reads the EIA API key from the environment variable `EIA_API_KEY` only. `data.py` reads no key file and never writes the key to disk. A key must never be committed to the repository.
- **Validation only:** `python -m oil_src.data --validate` checks the processed files and writes nothing.
- **Labels in the app:** The download button reads "Download filtered data (CSV)" and the date label reads "Latest observation".
