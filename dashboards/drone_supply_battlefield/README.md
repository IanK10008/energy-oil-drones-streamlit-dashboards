# From global supply to the battlefield: military drones, 2010-2025

**Repository note:** This folder holds the `drone_supply_battlefield` page of the multipage app. The environment, the dependencies and the Streamlit settings sit at the repository root, and the root README explains how to install and run the app. The data dictionary is in `DATA_DICTIONARY.md`, and the original working notebooks and notes are in `supplemental/`.

**Subject:** The global drone industry (`drone_industry`)

**Question:** Between 2010 and 2025, which countries supplied the world's military drones, how did the market's concentration and supplier mix change, and which of the platforms delivered to Russia and Ukraine in 2022-2025 are among the combat drones documented as lost by October 2026?

**Audience:** Arms-control and defence-trade policy analysts advising a non-aligned importing country (for example in Southeast Asia), who judge supplier dependence and need a neutral, sourced picture of who supplied each side of an active war.

The dashboard combines three counts that measure different things: SIPRI trend-indicator values (TIV), SIPRI units and Oryx vehicles. It shows them side by side and never adds, divides or ranks one against another.

## What the dashboard shows

- **The answer in brief:** four tiles. They show the top-3 suppliers' share in 2020-2025 against 2010-2014, the number of suppliers, the TIV delivered to Russia and to Ukraine in 2022-2025, and the number of matched platforms.
- **View 1. Who supplied the world's military drones, 2010-2025:** a stacked area of delivered TIV or units per year by supplier. Concentration tiles show the top-3 share, HHI, the number of suppliers and the average TIV per year. A table gives supplier shares by block of years (FT Visual Vocabulary: change over time).
- **View 2. Which suppliers delivered drones to Russia and Ukraine, before and during the war:** a Sankey diagram from supplier to recipient, preset to Russia and Ukraine in 2022-2025 (flow).
- **View 3. Combat drones documented as lost in the war:** Oryx's photo-confirmed combat-drone losses by side and platform, marked when the platform also appears in SIPRI's deliveries. A note gives the share of delivered units that Oryx's category leaves out (ranking).
- **View 4. Delivered platforms that also appear in the loss records:** SIPRI's delivered units and Oryx's documented losses for the three matched platforms, in two separate panels (comparison of two counts, not a ratio).

Python **3.11** is required. Direct dependencies are pinned in `requirements.txt` at the repository root (numpy 2.4.6, pandas 3.0.5, plotly 7.1.0, streamlit 1.63.0).

## Run the app

The app runs from the repository root with one environment (see the root README):

```powershell
python -m streamlit run app.py
```

This page can also run on its own. Starting from the repository root, with the root environment active:

```powershell
cd dashboards/drone_supply_battlefield
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m streamlit run app.py
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m streamlit run app.py`. A standalone run does not read the root `.streamlit/config.toml`, so the energy map then loads its world outlines from the internet. Add `--browser.gatherUsageStats false` to turn off usage statistics.

Offline (sample) mode reads only the bundled samples. Without the variable the app reads the processed files in `data/`, which are identical to the samples.

## Pipeline (`drone_src/data.py`)

1. **Extract** (`python -m drone_src.data --from-notebook-data FOLDER --update-sample`). This step reads the extracts written by the acquisition notebooks in `supplemental/` (not in this repository): `sipri_drone_deals.csv`, `sipri_drone_deliveries_by_year.csv` and `oryx_items.csv`.
   - SIPRI: it keeps delivery years 2010-2025 and adds SIPRI's uncertainty flag and comment per deal.
   - Oryx: it keeps the category "Unmanned Combat Aerial Vehicles" for both sides.
   - SIPRI offers a manual export only, so there is no automatic download.
2. **Derive:** adds the drone type (from SIPRI's weapon description), the block of years and the "also in SIPRI deliveries" flag. It then rebuilds the platform match table from a hand-made match list.
3. **Validate.** The pipeline stops on any of these:
   - a missing column or a repeated key;
   - a delivery year outside 2010-2025;
   - units or TIV that are zero or negative;
   - a weapon description without a drone type;
   - Oryx item rows that differ from Oryx's category totals (Russia 25, Ukraine 29);
   - a platform match that differs from its rebuild.
4. **Write** the three datasets to `data/`. The samples are the full datasets (387, 51 and 3 rows).

## Data

| Dataset | Rows | Source | Coverage |
|---|---|---|---|
| `sipri_deliveries` | 387 | SIPRI Arms Transfers Database, Stockholm International Peace Research Institute (SIPRI) | Delivery years 2010-2025, 17 suppliers, 85 recipients |
| `oryx_drone_losses` | 51 (54 vehicles) | Oryx, Russian and Ukrainian equipment loss pages | 24 February 2022 to the pages retrieved on 8 October 2026 |
| `platform_match` | 3 | Both | Bayraktar TB2, Mohajer-6, Searcher-2 / Forpost |

**SIPRI:**
- **Source:** [SIPRI Arms Transfers Database](https://www.sipri.org/databases/armstransfers), Stockholm International Peace Research Institute (SIPRI).
- **Retrieval:** trade register exported manually from the [SIPRI Arms Transfers Database export page](https://armstransfers.sipri.org/ArmsTransfer/TransferRegister) for delivery years 2000-2025 on 8 October 2026. The database was updated on 9 March 2026. DOI [10.55163/SAFC1241](https://doi.org/10.55163/SAFC1241).
- **Licence:** © SIPRI, free for non-commercial use with attribution. Commercial use must be licensed.

**Oryx:**
- **Sources:** [Russian losses](https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-equipment.html) and [Ukrainian losses](https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-ukrainian.html), retrieved on 8 October 2026.
- **Licence:** no open licence is stated on the pages (for example Creative Commons), so standard copyright applies. The dashboard is an academic coursework project that credits Oryx, keeps only counts, status labels and the links to Oryx's evidence, and will delete the data if the publisher asks.

**Latest observation:** none of the datasets has an observation date. SIPRI data are annual, and Oryx gives no date per item. Each view therefore shows "Latest observation: not applicable" and states its coverage instead.

**Why 2010:** SIPRI's drone deliveries in 2000-2009 are about 10% of the 2000-2025 drone TIV and come mainly from one supplier (Israel). They also include almost no cross-border armed drones.

**War date:** the full-scale invasion of Ukraine began on 24 February 2022 ([President of Russia, 2022](http://en.kremlin.ru/events/president/news/67843)), the start date of Oryx's lists.

### Missing observations

All required values are present. The SIPRI comment is empty when SIPRI gives none. SIPRI marks most drone deals' delivery numbers as uncertain; these records are kept and flagged (`delivery_uncertain`), not removed.

## Methods and limitations

- **TIV is not money.** It is SIPRI's index of the military capability transferred. It weighs large armed drones far above small ones, which is why the units measure tells a different story.
- **The split by year is approximate.** Each deal's number and TIV are split equally across its listed delivery years.
- **Concentration:** supplier shares use delivered TIV. HHI is the sum of the squared shares in % over all suppliers in the selected years.
- **Coverage gaps.**
  - SIPRI covers major arms only. Small commercial drones, domestic production (large in Ukraine) and unidentified transfers are missing.
  - Oryx covers combat drones with visual evidence only, so it forms a sample of visually confirmed records. It excludes one-way attack drones and loitering munitions, which were most of the units delivered in 2020-2025.
- **No causation, performance or harm claim.** A delivered platform that appears in a loss list is shown side by side only. The data cannot show how often a platform is lost, why, or by whom. The dashboard does not assess the legality, purpose or use of any transfer.

## Tests

`python -m pytest` checks four things:
- the samples rebuild exactly and pass validation;
- the key numbers (Russia 273.0 and Ukraine 480.9 TIV in 2022-2025; TB2 80 delivered and 26 documented as lost);
- every view renders and every control runs;
- each empty state shows its message.

With the root environment active (pytest is installed with `python -m pip install pytest==9.1.1`), run them from this folder:

```powershell
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m pytest -q
```

In bash, use `DASHBOARD_SAMPLE_MODE=1 python -m pytest -q`. Expected result: `5 passed`. The tests of the whole app run with the same command from the repository root.
