# Data dashboards: energy, oil and military drones

Three interactive Streamlit dashboards shown as three pages of one app, with an overview page at `/`. Each dashboard asks one analytical question, states its audience, and lets the reader filter the data, read the charts and download the filtered records.

| Page                                                                     | Question in short                                                                                                                                                                     | Data                                                                             |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **Energy transition and digital growth** (`/wdi-energy-digital`) | Did economies that cut the coal share of electricity while using more power grow their digital capacity faster, and which change came first?                                          | World Bank, World Development Indicators, 2015-2024                              |
| **United States oil inventories** (`/oil-inventories`)           | How did United States crude oil, fuel and Strategic Petroleum Reserve stocks move around COVID-19, the Russia-Ukraine war and the 2026 US-Iran conflict, against the 2019-2025 range? | U.S. Energy Information Administration, weekly stocks and spot prices, 2019-2026 |
| **Military drones: supply and losses** (`/military-drones`)      | Which countries supplied the military drones of the world in 2010-2025, and which platforms delivered to Russia and Ukraine appear among the documented losses?                       | SIPRI Arms Transfers Database and Oryx loss records                              |

The full question, audience, method and limitations of each dashboard are on its page and in `dashboards/<name>/README.md`.

## About this version

The three dashboards were built for UTS 36104 Data Visualisation and Narratives, Assignment 2 Part C, between September and October 2026, and submitted in October 2026. This repository is a reworked version that shows the three dashboards as three pages of one app, after an overview page. The analysis, data, charts and text of each dashboard are the same as in the submitted version, apart from the changes listed below.

- **Changes for the multipage version:**
  - **Package names:** the code package `src` carries a unique name in each dashboard (`wdi_src`, `oil_src`, `drone_src`), so the three dashboards run in one process. One sentence on the drone page names `drone_src/data.py` in place of `src/data.py`.
  - **Data dictionaries:** the course checker read a file named `dashboard.yml`. Its descriptive content (question, audience, sources, datasets and columns) now sits in `dashboards/<name>/DATA_DICTIONARY.md`.
  - **Settings between pages:** the filter settings of a page are kept when the reader moves to another page and comes back. Chart clicks and button states start fresh.

## Run the app

Python 3.11 is required.

```powershell
# Windows PowerShell, from the repository root
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DASHBOARD_SAMPLE_MODE = "1"
python -m streamlit run app.py
```

```bash
# macOS or Linux, from the repository root
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
DASHBOARD_SAMPLE_MODE=1 streamlit run app.py
```

- **Sample mode:** `DASHBOARD_SAMPLE_MODE=1` makes every page read only the data files in this repository and makes no network request.
- **One dashboard on its own:** each folder in `dashboards` still runs as a standalone app, for example `cd dashboards/us_oil_inventories` and `python -m streamlit run app.py`. A standalone run does not read the root `.streamlit/config.toml`, so the energy map then loads its world outlines from the internet. Add `--browser.gatherUsageStats false` to turn off usage statistics.

## Tests

```bash
python -m pip install pytest==9.1.1
python -m pytest -q
```

The command works in PowerShell and bash from the repository root. The tests set `DASHBOARD_SAMPLE_MODE=1` themselves.

`tests/test_multipage.py` checks four things:

1. **Pages open:** the overview page and every dashboard page run without an error.
2. **Settings kept:** filter settings survive a move to another page and back.
3. **Rebuild:** every dashboard rebuilds its processed data files from the bundled samples. The oil and drone files match byte for byte. The energy file matches in every row and column and in value to within 1e-8 relative, because the bundled `sample.csv` rounds some values to about ten significant digits while `processed.csv` keeps full precision.
4. **Dashboard tests:** the tests of each dashboard pass (6, 12 and 5 tests).

## Repository structure

```
app.py                       multipage entry point (navigation at the top)
requirements.txt             one environment for the whole app (pyproject.toml holds the same pins)
.streamlit/config.toml       Streamlit settings (static serving for the map)
home.py                      overview page with one entry for each dashboard
dashboards/
  wdi_energy_digital/        page 1: app.py, wdi_src/, data/, tests/, supplemental/, README.md, DATA_DICTIONARY.md
  us_oil_inventories/        page 2: app.py, oil_src/, data/, tests/, supplemental/, README.md, DATA_DICTIONARY.md
  drone_supply_battlefield/  page 3: app.py, drone_src/, data/, tests/, supplemental/, README.md, DATA_DICTIONARY.md
static/                      world outlines for the map on page 1 (sane-topojson, MIT licence in LICENSE-sane-topojson.txt)
tests/test_multipage.py      checks for the multipage app
```

## Data and how it was built

Each dashboard follows the same path: raw source data, then a processing step in `<package>/data.py`, then a processed file that the app reads. A sample copy of each processed file is bundled, so the app and the tests run without the raw data.

- **Raw data:** the raw downloads are not in this repository because of their size, an API key, or the terms of the source. The data dictionary of each dashboard names the source, the retrieval date and the command that refreshes the data.
- **Rebuild from the samples:** `python -m wdi_src.data` (or `oil_src`, `drone_src`), run from the dashboard folder with `DASHBOARD_SAMPLE_MODE=1`. It overwrites the processed files in `data/`. The energy file then differs from the committed one in the last digits.

## Supplemental material

The folder `supplemental` inside each dashboard folder holds the working notebooks and notes from the original work in September and October 2026. They are kept as they were run, with their code and outputs unchanged, and are not maintained. One note cell at the top of each notebook marks it as supplemental material.

- **Energy transition and digital growth:** the PowerShell commands used to download the World Development Indicators bulk file on 29 September 2026.
- **United States oil inventories:** five notebooks that explored and extracted the EIA spot price, short-term outlook, international and weekly stock data.
- **Military drones:** three notebooks that extracted and explored the Oryx loss records and the SIPRI arms transfer data.

**Limits:** the notebooks read raw data that is not in this repository, and their paths point to folders on the computer of the author. They do not run in this repository without changes. The oil notebooks need a personal EIA API key.

**Rebuilding a step:** the code, the saved outputs and the data dictionary of each dashboard show how each dataset was built. Readers who wish to rebuild a step can use them as a guide, for example with the help of an AI coding assistant. A rebuilt pipeline may not match the submitted data exactly.

## Sources and terms

| Source                                                                                                                                                                                                      | Publisher                                        | Retrieved  | Terms                                                                                                                               |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ | ---------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| [World Development Indicators](https://databank.worldbank.org/data/download/WDI_CSV.zip)                                                                                                                     | World Bank                                       | 2026-09-29 | Creative Commons Attribution 4.0 International (CC BY 4.0)                                                                          |
| [Weekly stocks](https://api.eia.gov/v2/petroleum/stoc/wstk/) and [spot prices](https://api.eia.gov/v2/petroleum/pri/spt/)                                                                                     | U.S. Energy Information Administration (EIA)     | 2026-10-03 | Public domain U.S. government data, with EIA cited as the source                                                                    |
| [SIPRI Arms Transfers Database](https://www.sipri.org/databases/armstransfers)                                                                                                                               | Stockholm International Peace Research Institute | 2026-10-08 | Free for non-commercial use with attribution. Commercial use must be licensed by SIPRI                                              |
| Oryx loss records ([Russia](https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-equipment.html), [Ukraine](https://www.oryxspioenkop.com/2022/02/attack-on-europe-documenting-ukrainian.html)) | Oryx                                             | 2026-10-08 | No open licence is stated, so standard copyright applies. The dashboard keeps only counts, status labels and links to Oryx evidence |

The world outlines in `static/world_110m.json` come from sane-topojson (MIT licence, see `static/LICENSE-sane-topojson.txt`).

## AI use

**During the coursework (September and October 2026)**

An AI declaration was submitted with the assignment. It names Claude (Anthropic) and Gemini (Google) and describes their use as follows.

- **Data exploration and sources:** Claude supported dataset exploration and access, with requests for direct links to the original resources so that a person could verify them. For the drone dashboard, Gemini Deep Research and Google Search located niche sources such as Oryx, and ideas were cross-checked between Gemini and Claude to refine the recommendations and definitions.
- **Questions and audience:** both systems assisted the brainstorming of audience insights and topic feasibility. The presentation keeps a conservative, objective tone so that readers can judge the evidence themselves.
- **Code and writing:** Claude generated most of the code for the data pipelines, the Streamlit dashboards and the analysis, and most of the dashboard text, under direct supervision. Several Claude agents worked at the same time, for example one on data access and one on Streamlit development. Markdown notes and chat logs served as shared memory between them.
- **Verification:** source links were opened by hand to confirm data access. The Oryx evidence links were checked to confirm that they come from the Oryx pages. Chart units and wording were inspected and corrected. Every "How to read" and "Limitation" section was reviewed for conservative wording and consistent units. The course checker and each dashboard were run by hand in a terminal.

**Rework for this repository (December 2026)**

Claude (Anthropic) was used to restructure the three dashboards into one multipage app, to rename the code packages, to write the overview page, the data dictionaries, the tests of the multipage app and the README files, and to check every page against the submitted version. The data processing, analysis and dashboard content were completed in September and October 2026 and were not changed.
