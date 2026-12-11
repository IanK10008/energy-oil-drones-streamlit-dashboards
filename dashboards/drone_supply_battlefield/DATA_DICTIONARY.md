# Data dictionary: military drones, 2010-2025

This dictionary describes the sources, datasets, columns and processing of the `drone_supply_battlefield` dashboard ("From global supply to the battlefield: military drones, 2010-2025"). It carries the descriptive content of the `dashboard.yml` file of the submitted version.

## Purpose

- **Title:** From global supply to the battlefield: military drones, 2010-2025
- **Subject:** `drone_industry`
- **Question:** Between 2010 and 2025, which countries supplied the world's military drones, how did the market's concentration and supplier mix change, and which of the platforms delivered to Russia and Ukraine in 2022-2025 are among the combat drones documented as lost by October 2026?
- **Audience:** Arms-control and defence-trade policy analysts advising a non-aligned importing country (for example in Southeast Asia), who judge supplier dependence and need a neutral, sourced picture of who supplied each side of an active war.
- **Entry point:** `app.py`
- **Sample-mode variable:** `DASHBOARD_SAMPLE_MODE`

## Sources

### `sipri`

- **Title:** SIPRI Arms Transfers Database
- **Publisher:** Stockholm International Peace Research Institute (SIPRI)
- **URL:** https://www.sipri.org/databases/armstransfers
- **Licence or terms:** "(c) SIPRI. Free for non-commercial use with attribution under SIPRI's terms and conditions (fair-use policy); commercial use must be authorised and licensed by SIPRI. DOI https://doi.org/10.55163/SAFC1241"
- **Retrieved:** 2026-10-08
- **Status:** snapshot
- **Update cadence:** Updated once a year (latest update 9 March 2026, covering deliveries to 2025).
- **Notes:** The trade register was exported manually from https://armstransfers.sipri.org/ArmsTransfer/TransferRegister for delivery years 2000-2025 on 2026-10-08. The acquisition notebook selected the drone deals from the weapon description. Deliveries are split equally across the listed delivery years. The dashboard keeps 2010-2025.

### `oryx_russia`

- **Title:** Attack On Europe: Documenting Russian Equipment Losses During The Russian Invasion Of Ukraine
- **Publisher:** Oryx
- **URL:** https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-equipment.html
- **Licence or terms:** "No open licence stated on the page (for example Creative Commons), so standard copyright applies. Used for academic coursework with attribution; the dashboard keeps only counts, status labels and links to Oryx's evidence, and will delete the data if the publisher asks"
- **Retrieved:** 2026-10-08
- **Status:** snapshot
- **Update cadence:** Updated continuously by Oryx as new visual evidence is found.
- **Notes:** Only the category Unmanned Combat Aerial Vehicles is used (25 vehicles on 2026-10-08).

### `oryx_ukraine`

- **Title:** Attack On Europe: Documenting Ukrainian Equipment Losses During The Russian Invasion Of Ukraine
- **Publisher:** Oryx
- **URL:** https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-ukrainian.html
- **Licence or terms:** Same text as `oryx_russia` above.
- **Retrieved:** 2026-10-08
- **Status:** snapshot
- **Update cadence:** Updated continuously by Oryx as new visual evidence is found.
- **Notes:** Only the category Unmanned Combat Aerial Vehicles is used (29 vehicles on 2026-10-08).

### Licence care

- **SIPRI:** The data are free for non-commercial use with attribution. Commercial use must be authorised and licensed by SIPRI.
- **Oryx:** No open licence is stated on the pages, so standard copyright applies. The dashboard is an academic coursework project that credits Oryx, keeps only counts, status labels and the links to Oryx's evidence, and will delete the data if the publisher asks.

## Datasets

All three datasets are CSV files in `data/`. Paths are relative to this folder.

| Dataset | Source ids | Sample file | Processed file | Format | Primary key | Minimum rows |
|---|---|---|---|---|---|---|
| `sipri_deliveries` | `sipri` | `data/sipri_deliveries_sample.csv` | `data/sipri_deliveries.csv` | csv | `deal_row_id`, `delivery_year` | 300 |
| `oryx_drone_losses` | `oryx_russia`, `oryx_ukraine` | `data/oryx_drone_losses_sample.csv` | `data/oryx_drone_losses.csv` | csv | `side`, `system`, `status`, `item_numbers` | 40 |
| `platform_match` | `sipri`, `oryx_russia`, `oryx_ukraine` | `data/platform_match_sample.csv` | `data/platform_match.csv` | csv | `platform` | 1 |

**Latest observation and date column:** No dataset has a date column or a latest observation date. SIPRI data are annual, and Oryx gives no date per item. Each view therefore shows "Latest observation: not applicable" and states its coverage instead.

### `sipri_deliveries`

| Column | Type | Role | Nullable | Allowed values or range | Unit or description |
|---|---|---|---|---|---|
| `deal_row_id` | string | identifier | no | | |
| `supplier` | string | geography | no | Austria, Belarus, China, Czechia, France, Germany, Iran, Israel, Italy, Poland, Portugal, South Africa, Sweden, Turkiye, United Arab Emirates, United Kingdom, United States | |
| `recipient` | string | geography | no | | |
| `weapon_designation` | string | dimension | no | | |
| `weapon_description` | string | dimension | no | armed drone, reconnaissance drone, (armed) reconnaissance drone, armed reconnaissance drone, maritime patrol drone, light aircraft/reconnaissance drone, loitering munition, one-way attack drone | |
| `drone_type` | string | dimension | no | Reconnaissance, Armed, Loitering munition, One-way attack | |
| `order_year` | integer | time | no | 1990 to 2025 | |
| `delivery_year` | integer | time | no | 2010 to 2025 | |
| `period_block` | string | dimension | no | 2010-2014, 2015-2019, 2020-2025 | |
| `units_allocated` | number | measure | no | 0.01 to 5000 | Units delivered in the year (deal total split equally across its delivery years) |
| `tiv_allocated` | number | measure | no | 0 to 1000 | SIPRI trend-indicator value, millions (not US dollars) |
| `delivery_uncertain` | boolean | dimension | no | | |
| `sipri_comment` | string | dimension | yes | | |

### `oryx_drone_losses`

| Column | Type | Role | Nullable | Allowed values or range | Unit or description |
|---|---|---|---|---|---|
| `side` | string | geography | no | Russia, Ukraine | |
| `system` | string | dimension | no | | |
| `origin_country` | string | geography | no | | |
| `status` | string | dimension | no | destroyed, destroyed on the ground, damaged, captured | |
| `item_numbers` | string | identifier | no | | |
| `n_items` | integer | measure | no | 1 to 20 | Vehicles with photo or video evidence |
| `also_in_sipri` | boolean | dimension | no | | |
| `evidence_url` | string | dimension | no | | |

### `platform_match`

| Column | Type | Role | Nullable | Allowed values or range | Unit or description |
|---|---|---|---|---|---|
| `platform` | string | identifier | no | Bayraktar TB2, Mohajer-6, Searcher-2 / Forpost | |
| `supplier` | string | geography | no | | |
| `recipient` | string | geography | no | | |
| `sipri_designation` | string | dimension | no | | |
| `oryx_system` | string | dimension | no | | |
| `loss_side` | string | geography | no | | |
| `first_delivery_year` | integer | time | no | 2010 to 2025 | |
| `last_delivery_year` | integer | time | no | 2010 to 2025 | |
| `delivered_units` | number | measure | no | 0 to 1000 | Units delivered according to SIPRI, 2010-2025 |
| `delivered_units_2022_2025` | number | measure | no | 0 to 1000 | Units delivered according to SIPRI, 2022-2025 |
| `delivered_tiv` | number | measure | no | 0 to 1000 | SIPRI trend-indicator value, millions (not US dollars) |
| `delivery_uncertain` | boolean | dimension | no | | |
| `documented_lost` | integer | measure | no | 1 to 100 | Vehicles documented as lost by Oryx |
| `match_basis` | string | dimension | no | | |

## Processing

- **Acquisition method:** manual. SIPRI offers a manual export only, so there is no automatic download.
- **Pipeline module:** `drone_src/data.py`. In the submitted version this module was `src/data.py`.
- **Rebuild command:** Run `python -m drone_src.data` from this folder with `DASHBOARD_SAMPLE_MODE=1`. The command reads the three sample files and re-derives the drone type, the block of years, the "also in SIPRI deliveries" flag and the platform match table. It then validates the three datasets and writes the three processed files. Without the variable and without options, the command does the same.
- **Samples and processed files:** The sample files are copies of the processed files. The extract step with `--update-sample` copies each validated processed file over its sample file. The samples are the full datasets (387, 51 and 3 rows).
- **Extract step:** `python -m drone_src.data --from-notebook-data FOLDER --update-sample` builds the datasets from the acquisition notebooks' extracts (`sipri_drone_deals.csv`, `sipri_drone_deliveries_by_year.csv` and `oryx_items.csv`). These extracts are not in this repository. The step refuses to run while `DASHBOARD_SAMPLE_MODE=1` is set.
- **Validation only:** `python -m drone_src.data --validate` checks the processed files and stops.
- **Download:** The dashboard offers a download of the filtered data, labelled "Download filtered data (CSV)".
- **Date label:** The dashboard labels its date line "Latest observation".
