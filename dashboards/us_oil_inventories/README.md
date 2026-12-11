# United States oil inventories as a shock absorber, 2019-2026

**Repository note:** This folder holds the `us_oil_inventories` page of the multipage app. The environment, the dependencies and the Streamlit settings sit at the repository root, and the root README explains how to install and run the app. The data dictionary is in `DATA_DICTIONARY.md`, and the original working notebooks and notes are in `supplemental/`.

**Subject:** The oil market (`oil_market`)

**Question:** How did United States commercial crude oil, gasoline, distillate fuel oil, jet fuel and Strategic Petroleum Reserve stocks move around the 2020 COVID-19 demand collapse, the 2022 Russia-Ukraine war and the 2026 US-Iran conflict, and how much of that buffer remained by September 2026 compared with the 2019-2025 range?

**Audience:** Fuel procurement and supply-risk managers at large United States fuel buyers, such as airlines, trucking companies and freight fleets, who decide whether to buy forward, hold their own stocks or rely on suppliers.

Python **3.11** is required. Direct dependencies are pinned in `requirements.txt` at the repository root (numpy 2.4.6, pandas 3.0.5, plotly 7.1.0, streamlit 1.63.0).

## What the dashboard shows

Four headline metrics give the position in the latest week (Strategic Petroleum Reserve level and change since the US-Iran conflict began, distillate fuel oil and jet fuel against the 2019-2025 mean, and the number of weeks of 2026 with distillate stocks below the 2019-2025 range). Five views follow, because view 4 has two parts: 4.1 (heatmap in %) and 4.2 (line chart in million barrels).

| View (container key) | FT chart type | What it answers | Controls |
|---|---|---|---|
| `stocks_vs_range` | Distribution over time (weekly stock against the 2019-2025 range band for the same week, with the reference years that set the top and bottom of the band, event timeline, half-year date ticks, metrics, band-year table and product table), with all weeks of 2019-2026 shown by default | Is each fuel stock unusually low or high for the time of the year? | Product, year shown, weeks shown (two typed or picked dates), event periods (clickable, and only events that overlap or touch can be combined) |
| `crude_buffer` | Part-to-whole (stacked area of commercial crude oil and the SPR, event timeline, metrics, period table and event table) | How much of the crude oil buffer is the government reserve, and how much of the reserve was used in each event? | Weeks shown |
| `stock_position_price` | Correlation (scatter of stock position against the weekly Brent price with a second trend line for the weekly WTI price, metrics for both prices, two tables) | When a stock lay below its normal range, did the Brent and WTI prices tend to be higher? | Product, year shown, weeks shown, event periods |
| `regional_stocks` (view 4.1) | Deviation (heatmap of the five PADD regions by week, metrics, regional table) | Which region is short of distillate fuel oil or jet fuel? | Product, year shown, weeks shown, event periods, regions |
| `regional_barrels` (view 4.2) | Distribution over time (one line panel per PADD region in million barrels against the 2019-2025 range band and mean, event timeline, metrics, region table) | How many barrels is each region short of, or above, its usual level? | Product, year shown, weeks shown, event periods, regions (own set of controls, independent of view 4.1) |

Every view shows its unit, the full source titles and publisher, the series names and EIA series IDs it uses, `Latest observation: 2026-09-25`, a "How to read this chart" note, a **Limitation:** list, the filtered records and a **Download filtered data (CSV)** button. Views 1, 3, 4.1 and 4.2 show an explanatory message and a header-only CSV when the selection is empty.

## Why a United States view

- **Weekly and current data:** The weekly stock series end in the week ending 2026-09-25, while the EIA international statistics retrieved on the same day are monthly and end in June 2026.
- **Product, regional and reserve detail:** Only the weekly data separate crude oil, gasoline, distillate fuel oil and jet fuel, the five PADD regions and the Strategic Petroleum Reserve.
- **Audience:** The audience buys fuel in the United States.

Limitation: the dashboard says nothing about stocks in Europe or Asia. The United States market was partly shielded in 2026 (the weekly Brent price exceeded the weekly WTI price by $8.2 per barrel on average in 2026, against $2.5 to $7.4 per year in 2019-2025). The data contain no weekly demand, futures prices or fuel prices.

## Run the app

The app runs from the repository root with one environment (see the root README):

```powershell
python -m streamlit run app.py
```

This page can also run on its own. Starting from the repository root, with the root environment active:

```powershell
cd dashboards/us_oil_inventories
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m streamlit run app.py
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m streamlit run app.py`. A standalone run does not read the root `.streamlit/config.toml`, so the energy map then loads its world outlines from the internet. Add `--browser.gatherUsageStats false` to turn off usage statistics.

The browser opens at http://localhost:8501. Stop the app with Ctrl + C.

If the app stops with `ModuleNotFoundError` (for example `No module named 'plotly'`), the packages are missing from the Python that runs Streamlit: activate the root virtual environment and install `requirements.txt` again. If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

## Pipeline (`oil_src/data.py`)

| Command | Mode | What it does |
|---|---|---|
| `python -m oil_src.data` with `DASHBOARD_SAMPLE_MODE=1` | Offline (used by the course checker in the submitted version) | Reads the three sample files, re-derives the derived columns, validates the datasets and writes the three processed files |
| `python -m oil_src.data --acquire` | Live | Downloads the 17 weekly stock series and the daily Brent (`RBRTE`) and WTI (`RWTC`) spot prices from the EIA API v2 into `data/raw/` (60-second timeouts, paging of 5,000 rows, clear error messages) |
| `python -m oil_src.data --from-notebook-data <folder>` | Live | Builds `data/raw/` from the CSV extracts written by the acquisition notebooks in `supplemental/` (not in this repository: `us_stocks_weekly.csv`, `brent_spot_daily.csv`, `wti_spot_daily.csv`) |
| `python -m oil_src.data` (sample mode unset) | Live | Transforms `data/raw/` into the three processed datasets and validates them |
| `python -m oil_src.data --update-sample` | Live | As above, then copies the validated datasets to the sample files |
| `python -m oil_src.data --validate` | Either | Validates the processed datasets only |

Unset the variable before live commands (`Remove-Item Env:DASHBOARD_SAMPLE_MODE` in PowerShell, `unset DASHBOARD_SAMPLE_MODE` in bash).

The live `--acquire` mode reads the API key from the environment variable `EIA_API_KEY` (for example `$env:EIA_API_KEY = "<your key>"` in PowerShell). **No API key is stored in this folder.** A free key is available from https://www.eia.gov/opendata/.

The submitted snapshot was built with `--from-notebook-data` from the EIA API v2 extracts retrieved on 3 October 2026, then `--update-sample`. Validation stops the pipeline on missing columns, missing values, duplicate keys (date and series), dates outside 2019-01-04 to 2026-09-25 or not on a Friday, a series without all 404 weeks, unknown series, products, regions, periods or positions, stocks or prices outside their plausible ranges, commercial crude oil plus the SPR differing from total crude oil stocks by more than 0.01 million barrels, and the five PADD regions differing from the national total by more than 0.05 million barrels.

## Data

Three record-level datasets, one per group of views. Each sample has the shape that the app reads, and the offline transform rebuilds each processed file from it. The data contain no personal information.

| Dataset | Views | Rows | Series |
|---|---|---|---|
| `product_stocks` (`data/product_stocks_sample.csv` → `data/product_stocks.csv`) | 1, 3 and the headline metrics | 2,020 (5 series x 404 weeks) | `WDISTUS1`, `WKJSTUS1`, `WGTSTUS1`, `WCESTUS1`, `W_EPC0_SAX_YCUOK_MBBL`, with the weekly mean Brent (`RBRTE`) and WTI (`RWTC`) prices |
| `crude_buffer` (`data/crude_buffer_sample.csv` → `data/crude_buffer.csv`) | 2 and the headline metrics | 808 (2 series x 404 weeks) | `WCESTUS1`, `WCSSTUS1` |
| `regional_stocks` (`data/regional_stocks_sample.csv` → `data/regional_stocks.csv`) | 4.1 and 4.2 | 4,040 (10 series x 404 weeks) | `WDISTP11` to `WDISTP51`, `WKJSTP11` to `WKJSTP51` |

Main columns: `date` (EIA week-ending Friday), `year`, `week_of_year` (ISO week, week 53 counted as 52), `series_id`, `product` or `stock_type`, `region`, `stock_mbbl` (million barrels), `ref_min_mbbl`, `ref_mean_mbbl`, `ref_max_mbbl` (2019-2025 values of the same week), `deviation_pct` (% difference from the reference mean), `position` (below, within or above the 2019-2025 range), `brent_usd_bbl` and `wti_usd_bbl` (weekly means, $ per barrel), `brent_trading_days` and `period` (Before COVID-19, COVID-19, COVID-19 and Russia-Ukraine war, Russia-Ukraine war, Russia-Ukraine war and US-Iran conflict, where the periods do not overlap and name every event under way in a week).

| Source | Publisher | URL | Licence |
|---|---|---|---|
| Weekly Stocks of Crude Oil and Petroleum Products (EIA API v2, petroleum/stoc/wstk) | U.S. Energy Information Administration (EIA) | https://api.eia.gov/v2/petroleum/stoc/wstk/ | Public domain (U.S. government data). EIA asks users to cite EIA |
| Spot Prices for Crude Oil and Petroleum Products (EIA API v2, petroleum/pri/spt) | U.S. Energy Information Administration (EIA), with prices compiled by Refinitiv, an LSEG business | https://api.eia.gov/v2/petroleum/pri/spt/ | As above. EIA notes that content licensed by private companies may carry copyright, so only weekly means are stored |

Definitions follow the EIA pages "Table Definitions, Sources, and Explanatory Notes" for stocks (https://www.eia.gov/dnav/pet/TblDefs/pet_stoc_wstk_tbldef2.asp) and spot prices (https://www.eia.gov/dnav/pet/tbldefs/pet_pri_spt_tbldef2.asp).

### Event periods

| Event | First day | Last day | Weeks |
|---|---|---|---|
| COVID-19 | 2020-03-11 (the World Health Organization characterised COVID-19 as a pandemic) | 2023-05-05 (the WHO Director-General declared an end to COVID-19 as a global health emergency) | 2020-03-13 to 2023-05-05 |
| Russia-Ukraine war | 2022-02-24 (start of the full-scale invasion) | continuing | 2022-02-25 to 2026-09-25 (latest week) |
| US-Iran conflict 2026 | 2026-02-28, a Saturday (the United States and Israel launched strikes on Iran, and the first trading day was 2026-03-02) | continuing | 2026-03-06 to 2026-09-25 (latest week) |

A week belongs to an event when its Friday lies on or after the first day and, for COVID-19, on or before the last day. The events overlap: COVID-19 and the Russia-Ukraine war from 24 February 2022 to 5 May 2023, and the Russia-Ukraine war and the US-Iran conflict from 28 February 2026 to the latest week. Views 1, 2 and 4.2 draw each event in its own lane above the chart, so the overlaps are visible, and the `period` column splits the weeks into five periods that do not overlap:

| Period | Weeks |
|---|---|
| Before COVID-19 | 2019-01-04 to 2020-03-06 |
| COVID-19 | 2020-03-13 to 2022-02-18 |
| COVID-19 and Russia-Ukraine war | 2022-02-25 to 2023-05-05 |
| Russia-Ukraine war | 2023-05-12 to 2026-02-27 |
| Russia-Ukraine war and US-Iran conflict | 2026-03-06 to 2026-09-25 |

In views 1, 3, 4.1 and 4.2 a click on an event period sets the dates to that event. Events that overlap or touch can be combined, while COVID-19 and the US-Iran conflict, which never overlap, can only be combined together with the Russia-Ukraine war.

References for the dates:

- COVID-19 start: [WHO Director-General opening remarks at the media briefing on COVID-19, 11 March 2020](https://www.who.int/news-room/speeches/item/who-director-general-s-opening-remarks-at-the-media-briefing-on-covid-19---11-march-2020)
- COVID-19 end: [UN News, WHO chief declares end to COVID-19 as a global health emergency, 5 May 2023](https://news.un.org/en/story/2023/05/1136367)
- Russia-Ukraine war: [Address by the President of the Russian Federation, 24 February 2022 (kremlin.ru)](http://en.kremlin.ru/events/president/news/67843)
- US-Iran conflict 2026: [ABC News, 4 phases of the Iran war: key moments from the start of Operation Epic Fury](https://abcnews.com/International/4-phases-iran-war-key-moments-start-epic/story?id=132703824)

Background references for view 2 (reports, not measured in the data):

- 2022 release of 180 million barrels: [Bipartisan Policy Center, How the U.S. Strategic Petroleum Reserve Works, 30 July 2026](https://bipartisanpolicy.org/explainer/how-the-u-s-strategic-petroleum-reserve-works/)
- Refill price of $79 per barrel or below, March 2024: [U.S. Department of Energy, Two Solicitations to Purchase Oil for Strategic Petroleum Reserve Replenishment](https://www.energy.gov/ceser/articles/us-department-energy-announces-two-solicitations-purchase-oil-strategic-petroleum)
- Cancelled purchases, April 2024: [E&E News, DOE cancels purchases for strategic oil reserve](https://www.eenews.net/articles/doe-cancels-purchases-for-strategic-oil-reserve/)
- First use of the reserve after the strikes on Iran, March 2026: [Al Jazeera, Why the US Strategic Petroleum Reserve matters amid US-Iran tensions](https://www.aljazeera.com/economy/2026/7/9/why-the-us-strategic-petroleum-reserve-matters-amid-us-iran-tensions)

### Missing observations

None of the 16 stock series in the three datasets has a missing week between 2019-01-04 and 2026-09-25, and every week has a weekly mean Brent and WTI price. In 56 of the 404 weeks the Brent mean rests on fewer than five trading days because of market holidays (at least three trading days in every week). Missing days are never filled. The raw weekly extract held 181 series. The dashboard uses 17 of them (16 in the datasets and `WCRSTUS1`, total crude oil stocks, for the validation check), and all 471 empty values of the raw extract lie in propane and propylene series that the dashboard does not use.

## Methods and limitations

* **Reference range:** For each series and ISO week of the year, the lowest value, the mean and the highest value of 2019 to 2025. A stock counts as below (above) the range when it lies below the lowest (above the highest) value.
* **Event and period changes:** The value in the last week minus the value in the week before the first week. The changes of the five periods add up to the change over the whole window. The changes of the three events share weeks and do not add up.
* **Correlation:** Spearman rank correlation between the stock position and the weekly mean Brent price and between the stock position and the weekly mean WTI price, shown across the whole window and within each colour group of view 3. A week takes the colour of the latest event to have begun among the events under way (only the clicked events when some are clicked), so the weeks from 2022-02-25 to 2023-05-05 are coloured as the Russia-Ukraine war. Brent and WTI moved almost together, so the WTI trend line mostly confirms the Brent one.
* **Limitation:** The results are associations in time and do not show that stocks moved prices or the reverse, since supply shocks, demand, interest rates, the US dollar and policy can move both.
* **Limitation:** Neighbouring weeks are not independent, so the correlation overstates a week-by-week link, and no confidence interval is reported. The association differs from group to group and is positive in some groups.
* **Limitation:** The weekly stocks are EIA survey estimates that EIA later revises. The reference range covers only seven years and includes the 2020 and 2022 shocks.
* **Limitation:** The event dates follow official announcements and news reports, and markets can react before or after them. The two conflicts continue, so their windows end with the latest week of the data.
* **Regional views:** Each PADD region is compared with its own range for the same week. View 4.1 shows the difference in %, so small and large regions weigh the same, and view 4.2 shows million barrels, so the size of a gap is visible. The five regions add up to the national total.
* **Limitation:** The Strategic Petroleum Reserve changes through government decisions (sales, exchanges, refills), so a change does not measure how much the market needed. A low regional stock does not prove a local shortage, because pipelines and ships move fuel between regions.
* **Limitation:** United States data only. There is no weekly demand (so no days of supply), no futures and no fuel prices.

## Tests

With the root environment active (pytest is installed with `python -m pip install pytest==9.1.1`), run the tests of this dashboard from this folder:

```powershell
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m pytest -q
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m pytest -q`. Expected result: `12 passed`. The tests of the whole app run with the same command from the repository root.
