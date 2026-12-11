"""Acquire, transform and validate the dashboard's World Development Indicators panel.

The whole data pipeline lives in this module so its lineage can be inspected:

* ``acquire()`` downloads the six indicators and the country classification from
  the World Bank API into ``data/raw/`` (live mode only).
* ``extract_from_bulk()`` builds the same raw files from a locally downloaded WDI
  bulk CSV release (``WDICSV.csv`` + ``WDICountry.csv``).  The submitted snapshot
  was built this way from the release downloaded on 29 September 2026.
* ``transform()`` turns the raw files into the tidy country-year panel.
* ``validate()`` checks the panel against the documented contract and stops the
  pipeline (raises ``ValueError``) when an expectation is broken.

Offline mode (``DASHBOARD_SAMPLE_MODE=1``) only reads ``data/sample.csv``,
validates it and writes ``data/processed.csv``.  Presentation lives in
``views.py``; derived analysis lives in ``analysis.py``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample.csv"
PROCESSED = ROOT / "data" / "processed.csv"
RAW_DIR = ROOT / "data" / "raw"
RAW_VALUES = RAW_DIR / "wdi_values.csv"
RAW_COUNTRIES = RAW_DIR / "wdi_countries.csv"

FIRST_YEAR, LAST_YEAR = 2015, 2024
API = "https://api.worldbank.org/v2"
TIMEOUT_SECONDS = 60

# indicator code -> (panel column, short label, unit, minimum, maximum)
INDICATORS: dict[str, tuple[str, str, str, float, float]] = {
    "EG.ELC.COAL.ZS": ("coal_share_pct", "Coal share of electricity production",
                       "Percentage of total electricity production", 0.0, 100.0),
    "EG.USE.ELEC.KH.PC": ("electricity_kwh_per_capita", "Electric power consumption",
                          "Kilowatt-hours per person (per capita)", 0.0, 100000.0),
    "BX.GSR.CCIS.ZS": ("ict_service_exports_pct", "ICT service exports",
                       "Percentage of total service exports (balance of payments basis)", 0.0, 100.0),
    "IT.NET.SECR.P6": ("secure_servers_per_million", "Secure Internet servers",
                       "Secure servers per one million people", 0.0, 10000000.0),
    "IT.NET.USER.ZS": ("internet_users_pct", "Individuals using the Internet",
                       "Percentage of the population", 0.0, 100.0),
    "NY.GDP.PCAP.PP.KD": ("gdp_per_capita_ppp", "GDP per capita, PPP",
                          "Constant 2021 international dollars (purchasing power parity)", 0.0, 300000.0),
}
MEASURES = [spec[0] for spec in INDICATORS.values()]

REGIONS = [
    "East Asia & Pacific", "Europe & Central Asia", "Latin America & Caribbean",
    "Middle East & North Africa", "North America", "South Asia", "Sub-Saharan Africa",
]
INCOME_GROUPS = [
    "Low income", "Lower middle income", "Upper middle income", "High income", "Not classified",
]
# The API names two regions slightly differently from the bulk CSV.
REGION_ALIASES = {
    "Middle East, North Africa, Afghanistan & Pakistan": "Middle East & North Africa",
    "Latin America & the Caribbean": "Latin America & Caribbean",
}
COLUMNS = ["date", "year", "country_code", "country", "region", "income_group", *MEASURES]
KEY = ["date", "country_code"]
MINIMUM_ROWS = 1000


# --------------------------------------------------------------------------- #
# Acquisition (live mode)
# --------------------------------------------------------------------------- #
def _get_json(url: str):
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
        sys.exit(
            f"Could not fetch {url}: {error}.\n"
            "Check your internet connection, or build the raw files from a local WDI bulk "
            "download with `python -m wdi_src.data --from-bulk <folder>`, or run offline with "
            "DASHBOARD_SAMPLE_MODE=1 to use the bundled sample."
        )


def acquire() -> None:
    """Download the six indicators and the country list from the World Bank API."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for code in INDICATORS:
        url = (f"{API}/country/all/indicator/{code}?format=json"
               f"&date={FIRST_YEAR}:{LAST_YEAR}&per_page=20000")
        payload = _get_json(url)
        if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
            sys.exit(f"Unexpected API response for {code}: {str(payload)[:300]}")
        for record in payload[1]:
            rows.append({"country_code": record["countryiso3code"], "indicator_code": code,
                         "year": int(record["date"]), "value": record["value"]})
        print(f"Fetched {code}")
    countries = []
    payload = _get_json(f"{API}/country?format=json&per_page=400")
    for record in payload[1]:
        region = record["region"]["value"].strip()
        if region == "Aggregates":
            continue
        income = record["incomeLevel"]["value"].strip()
        countries.append({"country_code": record["id"], "country": record["name"],
                          "region": REGION_ALIASES.get(region, region),
                          "income_group": income if income in INCOME_GROUPS else "Not classified"})
    pd.DataFrame(rows).to_csv(RAW_VALUES, index=False)
    pd.DataFrame(countries).to_csv(RAW_COUNTRIES, index=False)
    print(f"Wrote {RAW_VALUES} and {RAW_COUNTRIES}")


def extract_from_bulk(folder: Path) -> None:
    """Build the raw files from a local WDI bulk CSV download (WDICSV.csv, WDICountry.csv)."""
    folder = Path(folder)
    values_path, country_path = folder / "WDICSV.csv", folder / "WDICountry.csv"
    if not values_path.is_file() or not country_path.is_file():
        sys.exit(f"Expected WDICSV.csv and WDICountry.csv in {folder}")
    meta = pd.read_csv(country_path, encoding="utf-8-sig", dtype=str,
                       keep_default_na=False, na_values=[""])
    meta = meta.loc[meta["Region"].notna()]  # rows without a region are aggregates
    countries = pd.DataFrame({
        "country_code": meta["Country Code"], "country": meta["Table Name"],
        "region": meta["Region"].map(lambda r: REGION_ALIASES.get(r, r)),
        "income_group": meta["Income Group"].fillna("Not classified"),
    })
    years = [str(y) for y in range(FIRST_YEAR, LAST_YEAR + 1)]
    wide = pd.read_csv(values_path, encoding="utf-8-sig",
                       usecols=["Country Code", "Indicator Code", *years],
                       dtype={"Country Code": str, "Indicator Code": str},
                       keep_default_na=False, na_values=[""])
    wide = wide.loc[wide["Indicator Code"].isin(INDICATORS)
                    & wide["Country Code"].isin(countries["country_code"])]
    long = wide.melt(id_vars=["Country Code", "Indicator Code"], var_name="year", value_name="value")
    long = long.rename(columns={"Country Code": "country_code", "Indicator Code": "indicator_code"})
    long["year"] = long["year"].astype(int)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    long.to_csv(RAW_VALUES, index=False)
    countries.to_csv(RAW_COUNTRIES, index=False)
    print(f"Wrote {len(long)} values and {len(countries)} countries to {RAW_DIR}")


# --------------------------------------------------------------------------- #
# Transformation and validation
# --------------------------------------------------------------------------- #
def transform(values_path: Path = RAW_VALUES, countries_path: Path = RAW_COUNTRIES) -> pd.DataFrame:
    """Turn the raw long-format extract into the tidy country-year panel."""
    values = pd.read_csv(values_path, dtype={"country_code": str, "indicator_code": str},
                         keep_default_na=False, na_values=[""])
    countries = pd.read_csv(countries_path, dtype=str, keep_default_na=False, na_values=[""])
    values = values.loc[values["country_code"].isin(countries["country_code"])
                        & values["year"].between(FIRST_YEAR, LAST_YEAR)]
    panel = (values.assign(column=values["indicator_code"].map(lambda c: INDICATORS[c][0]))
             .pivot_table(index=["country_code", "year"], columns="column", values="value",
                          aggfunc="first", dropna=False))
    grid = pd.MultiIndex.from_product(
        [sorted(countries["country_code"]), range(FIRST_YEAR, LAST_YEAR + 1)],
        names=["country_code", "year"])
    panel = panel.reindex(grid).reset_index()
    for column in MEASURES:
        if column not in panel:
            panel[column] = pd.NA
    panel = panel.merge(countries, on="country_code", how="left")
    panel["date"] = panel["year"].astype(str) + "-12-31"
    return tidy(panel)


def tidy(frame: pd.DataFrame) -> pd.DataFrame:
    """Order columns and rows consistently and fix column types."""
    frame = frame[COLUMNS].copy()
    frame["year"] = pd.to_numeric(frame["year"], errors="raise").astype("int64")
    frame["date"] = pd.to_datetime(frame["date"], errors="raise").dt.strftime("%Y-%m-%d")
    for column in ("country_code", "country", "region", "income_group"):
        frame[column] = frame[column].astype(str)
    for column in MEASURES:
        frame[column] = pd.to_numeric(frame[column], errors="raise").astype("float64")
    return frame.sort_values(["country", "year"]).reset_index(drop=True)


def validate(frame: pd.DataFrame) -> None:
    """Stop the pipeline if the panel breaks a documented expectation."""
    missing = [c for c in COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if len(frame) < MINIMUM_ROWS:
        raise ValueError(f"Expected at least {MINIMUM_ROWS} rows, found {len(frame)}")
    if frame.duplicated(KEY).any():
        raise ValueError("Duplicate (date, country_code) keys found")
    identifiers = ["date", "year", "country_code", "country", "region", "income_group"]
    if frame[identifiers].isna().any().any():
        raise ValueError("Identifier or dimension columns contain missing values")
    years = pd.to_numeric(frame["year"], errors="raise")
    if not years.between(FIRST_YEAR, LAST_YEAR).all():
        raise ValueError(f"Year outside the documented period {FIRST_YEAR}-{LAST_YEAR}")
    dates = pd.to_datetime(frame["date"], errors="raise")
    if not ((dates.dt.year == years) & (dates.dt.month == 12) & (dates.dt.day == 31)).all():
        raise ValueError("Each date must be 31 December of its year")
    if not frame["country_code"].map(lambda c: bool(re.fullmatch(r"[A-Z0-9]{3}", c))).all():
        raise ValueError("Country codes must be three-character World Bank codes")
    if not frame["region"].isin(REGIONS).all():
        raise ValueError(f"Unexpected region: {sorted(set(frame['region']) - set(REGIONS))}")
    if not frame["income_group"].isin(INCOME_GROUPS).all():
        raise ValueError(f"Unexpected income group: {sorted(set(frame['income_group']) - set(INCOME_GROUPS))}")
    if frame.groupby("country_code")[["country", "region", "income_group"]].nunique().gt(1).any().any():
        raise ValueError("A country's name, region or income group changes between years")
    for code, (column, label, unit, low, high) in INDICATORS.items():
        values = pd.to_numeric(frame[column], errors="raise").dropna()
        if values.empty:
            raise ValueError(f"No values for {label} ({code})")
        if not values.between(low, high).all():
            raise ValueError(f"{label} ({code}) outside plausible range {low}-{high} {unit}")
    latest = frame.loc[years == LAST_YEAR, MEASURES].notna().sum()
    for column, count in latest.items():
        if count < 20:
            print(f"WARNING: only {count} countries report {column} in {LAST_YEAR}; "
                  "the dashboard states this coverage limitation.", file=sys.stderr)


def read_panel(path: Path) -> pd.DataFrame:
    """Read a panel CSV preserving identifiers exactly (only empty fields are missing)."""
    return pd.read_csv(path, dtype={"date": str, "country_code": str, "country": str,
                                    "region": str, "income_group": str},
                       keep_default_na=False, na_values=[""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--acquire", action="store_true",
                        help="Download raw data from the World Bank API into data/raw/ and stop")
    parser.add_argument("--from-bulk", type=Path, metavar="FOLDER",
                        help="Build data/raw/ from a local WDI bulk CSV folder and stop")
    parser.add_argument("--update-sample", action="store_true",
                        help="After a live transform, also copy the result to data/sample.csv")
    parser.add_argument("--validate", action="store_true",
                        help="Validate data/processed.csv and stop")
    args = parser.parse_args()
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"

    if args.acquire or args.from_bulk:
        if sample_mode:
            parser.error("Unset DASHBOARD_SAMPLE_MODE before refreshing raw data")
        acquire() if args.acquire else extract_from_bulk(args.from_bulk)
        return
    if args.validate:
        validate(tidy(read_panel(PROCESSED)))
        print("Processed data valid")
        return

    if sample_mode:
        frame = tidy(read_panel(SAMPLE))
    else:
        if not (RAW_VALUES.exists() and RAW_COUNTRIES.exists()):
            acquire()
        frame = transform()
    validate(frame)
    PROCESSED.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(PROCESSED, index=False)
    print(f"Validated and wrote {len(frame)} rows to {PROCESSED}")
    if args.update_sample and not sample_mode:
        shutil.copyfile(PROCESSED, SAMPLE)
        print(f"Copied the validated panel to {SAMPLE}")


if __name__ == "__main__":
    main()
