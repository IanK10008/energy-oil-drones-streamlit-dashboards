"""Acquire, transform and validate the three datasets of the United States oil inventories dashboard.

The whole data pipeline lives in this module so that its lineage can be inspected:

* ``acquire()`` downloads the weekly stock series and the daily Brent and WTI spot prices from the
  EIA API v2 into ``data/raw/`` (live mode only, and the API key is read from the environment variable
  ``EIA_API_KEY`` and is never written to disk).
* ``extract_from_notebook_data()`` builds the same raw files from the CSV extracts written by the
  acquisition notebooks (``us_stocks_weekly.csv``, ``brent_spot_daily.csv``, ``wti_spot_daily.csv``).
  The submitted snapshot was built this way from the extracts retrieved on 3 October 2026.
* ``transform()`` turns the raw files into the three record-level datasets.
* ``derive()`` adds the derived columns (week of the year, the 2019-2025 reference range for the same
  week, the deviation from the reference mean and the period label).  Offline mode re-derives them
  from the sample, so the processed outputs are rebuilt from the bundled sample.
* ``validate()`` checks every dataset against the documented contract and stops the pipeline
  (raises ``ValueError``) when an expectation is broken.

Offline mode (``DASHBOARD_SAMPLE_MODE=1``) reads only the three sample files, re-derives and validates
them, and writes the three processed files.  Presentation lives in ``views.py`` and derived analysis
lives in ``analysis.py``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW_DIR = DATA / "raw"
RAW_STOCKS = RAW_DIR / "eia_weekly_stocks.csv"
RAW_PRICES = RAW_DIR / "eia_spot_prices_daily.csv"

# dataset id -> (sample file, processed output)
DATASETS = {
    "product_stocks": (DATA / "product_stocks_sample.csv", DATA / "product_stocks.csv"),
    "crude_buffer": (DATA / "crude_buffer_sample.csv", DATA / "crude_buffer.csv"),
    "regional_stocks": (DATA / "regional_stocks_sample.csv", DATA / "regional_stocks.csv"),
}

FIRST_DATE, LAST_DATE = "2019-01-04", "2026-09-25"
REFERENCE_YEARS = (2019, 2025)
API = "https://api.eia.gov/v2"
TIMEOUT_SECONDS = 60
PAGE_LENGTH = 5000

# Weekly stock series used by the dashboard (EIA series ID -> name as published by EIA).
PRODUCT_SERIES = {
    "WDISTUS1": "Distillate fuel oil",
    "WKJSTUS1": "Kerosene-type jet fuel",
    "WGTSTUS1": "Total gasoline",
    "WCESTUS1": "Commercial crude oil",
    "W_EPC0_SAX_YCUOK_MBBL": "Cushing crude oil",
}
BUFFER_SERIES = {
    "WCESTUS1": "Commercial crude oil",
    "WCSSTUS1": "Strategic Petroleum Reserve",
}
TOTAL_CRUDE_SERIES = "WCRSTUS1"  # used only to check that commercial + SPR = total
REGIONS = ["PADD 1 East Coast", "PADD 2 Midwest", "PADD 3 Gulf Coast", "PADD 4 Rocky Mountain",
           "PADD 5 West Coast"]
REGIONAL_PRODUCTS = ["Distillate fuel oil", "Kerosene-type jet fuel"]
REGIONAL_SERIES = {
    **{f"WDISTP{n}1": ("Distillate fuel oil", region) for n, region in enumerate(REGIONS, start=1)},
    **{f"WKJSTP{n}1": ("Kerosene-type jet fuel", region) for n, region in enumerate(REGIONS, start=1)},
}
NATIONAL_FOR_PRODUCT = {"Distillate fuel oil": "WDISTUS1", "Kerosene-type jet fuel": "WKJSTUS1"}
SERIES_NAMES = {
    "WDISTUS1": "U.S. Ending Stocks of Distillate Fuel Oil",
    "WKJSTUS1": "U.S. Ending Stocks of Kerosene-Type Jet Fuel",
    "WGTSTUS1": "U.S. Ending Stocks of Total Gasoline",
    "WCESTUS1": "U.S. Ending Stocks excluding SPR of Crude Oil",
    "W_EPC0_SAX_YCUOK_MBBL": "Cushing, OK Ending Stocks excluding SPR of Crude Oil",
    "WCSSTUS1": "U.S. Ending Stocks of Crude Oil in SPR",
    "WCRSTUS1": "U.S. Ending Stocks of Crude Oil",
    "RBRTE": "Europe Brent Spot Price FOB",
    "RWTC": "Cushing, OK WTI Spot Price FOB",
    **{sid: f"{region.split(' ', 2)[2]} ({' '.join(region.split(' ')[:2])}) Ending Stocks of "
            f"{'Distillate Fuel Oil' if product.startswith('Distillate') else 'Kerosene-Type Jet Fuel'}"
       for sid, (product, region) in REGIONAL_SERIES.items()},
}
STOCK_SERIES = sorted({*PRODUCT_SERIES, *BUFFER_SERIES, TOTAL_CRUDE_SERIES, *REGIONAL_SERIES})
PRICE_SERIES = {"RBRTE": "brent_usd_bbl", "RWTC": "wti_usd_bbl"}

# Period labels: (label, first week-ending date, last week-ending date).  The three events overlap, so the
# labels split the window into phases that name every event under way in a week: COVID-19 runs from the
# week after 11 March 2020 to the week ending 5 May 2023, the Russia-Ukraine war from the week after
# 24 February 2022 and the US-Iran conflict from the week after 28 February 2026, both to the latest week.
PERIODS = [
    ("Before COVID-19", "2019-01-04", "2020-03-06"),
    ("COVID-19", "2020-03-13", "2022-02-18"),
    ("COVID-19 and Russia-Ukraine war", "2022-02-25", "2023-05-05"),
    ("Russia-Ukraine war", "2023-05-12", "2026-02-27"),
    ("Russia-Ukraine war and US-Iran conflict", "2026-03-06", "2026-09-25"),
]
PERIOD_LABELS = [label for label, _, _ in PERIODS]
POSITIONS = ["Below the 2019-2025 range", "Within the 2019-2025 range", "Above the 2019-2025 range"]

# Column contracts (column -> pandas kind).  "derived" columns are recomputed by derive().
COLUMNS = {
    "product_stocks": {
        "date": "date", "year": "int", "week_of_year": "int", "series_id": "str", "product": "str",
        "stock_mbbl": "float", "ref_min_mbbl": "float", "ref_mean_mbbl": "float", "ref_max_mbbl": "float",
        "deviation_pct": "float", "position": "str", "brent_usd_bbl": "float", "wti_usd_bbl": "float",
        "brent_trading_days": "int", "period": "str",
    },
    "crude_buffer": {
        "date": "date", "year": "int", "series_id": "str", "stock_type": "str", "stock_mbbl": "float",
        "period": "str",
    },
    "regional_stocks": {
        "date": "date", "year": "int", "week_of_year": "int", "series_id": "str", "product": "str",
        "region": "str", "stock_mbbl": "float", "ref_min_mbbl": "float", "ref_mean_mbbl": "float",
        "ref_max_mbbl": "float", "deviation_pct": "float", "position": "str", "period": "str",
    },
}
KEY = ["date", "series_id"]
WEEKS = 404  # weekly observations from 2019-01-04 to 2026-09-25
STOCK_RANGE_MBBL = {  # plausible range of each stock series, million barrels
    "WDISTUS1": (50, 250), "WKJSTUS1": (20, 80), "WGTSTUS1": (150, 300), "WCESTUS1": (300, 600),
    "W_EPC0_SAX_YCUOK_MBBL": (5, 90), "WCSSTUS1": (100, 800),
}


# --------------------------------------------------------------------------- #
# Acquisition (live mode)
# --------------------------------------------------------------------------- #
def _api_key() -> str:
    key = os.getenv("EIA_API_KEY", "").strip()
    if not key or key in {"your_api_key_here", "replace_me", "changeme"}:
        sys.exit("Set the environment variable EIA_API_KEY to your own EIA API key before running "
                 "`python -m oil_src.data --acquire` (a free key is available at https://www.eia.gov/opendata/). "
                 "The key is read from the environment only and is never written to a file.")
    return key


def _get_json(route: str, params: list[tuple[str, str]]) -> dict:
    url = f"{API}/{route}/data/?{urlencode(params)}"
    shown = url.replace(params[0][1], "***")
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except HTTPError as error:
        hint = " The API key was refused. Check EIA_API_KEY." if error.code == 403 else ""
        sys.exit(f"EIA API returned HTTP {error.code} for {shown}.{hint}")
    except (URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
        sys.exit(f"Could not fetch {shown}: {error}.\nCheck the internet connection, build the raw files "
                 "from the notebook extracts with `python -m oil_src.data --from-notebook-data <folder>`, or run "
                 "offline with DASHBOARD_SAMPLE_MODE=1 to use the bundled samples.")


def _fetch(route: str, frequency: str, series: list[str], start: str) -> pd.DataFrame:
    """Download every page of one route for the listed series (5,000 rows per request)."""
    key, rows, offset = _api_key(), [], 0
    while True:
        params = [("api_key", key), ("frequency", frequency), ("data[0]", "value"), ("start", start),
                  ("end", LAST_DATE), ("sort[0][column]", "period"), ("sort[0][direction]", "asc"),
                  ("sort[1][column]", "series"), ("sort[1][direction]", "asc"),
                  ("offset", str(offset)), ("length", str(PAGE_LENGTH))]
        params += [("facets[series][]", s) for s in series]
        payload = _get_json(route, params)["response"]
        batch = payload.get("data", [])
        rows.extend(batch)
        offset += len(batch)
        if not batch or offset >= int(payload.get("total", 0)):
            break
    frame = pd.DataFrame(rows)
    if frame.empty:
        sys.exit(f"EIA API returned no rows for {route}")
    return frame


def acquire() -> None:
    """Download the weekly stocks and the daily Brent and WTI spot prices into data/raw/."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stocks = _fetch("petroleum/stoc/wstk", "weekly", STOCK_SERIES, FIRST_DATE)
    prices = _fetch("petroleum/pri/spt", "daily", list(PRICE_SERIES), "2018-12-29")
    _write_raw(stocks, prices)


def extract_from_notebook_data(folder: Path) -> None:
    """Build data/raw/ from the CSV extracts written by the acquisition notebooks."""
    folder = Path(folder)
    paths = [folder / name for name in ("us_stocks_weekly.csv", "brent_spot_daily.csv", "wti_spot_daily.csv")]
    for path in paths:
        if not path.is_file():
            sys.exit(f"Expected {path.name} in {folder}")
    read = lambda p: pd.read_csv(p, dtype={"period": str, "series": str}, keep_default_na=False, na_values=[""])
    stocks = read(paths[0])
    prices = pd.concat([read(paths[1]), read(paths[2])], ignore_index=True)
    _write_raw(stocks, prices)


def _write_raw(stocks: pd.DataFrame, prices: pd.DataFrame) -> None:
    stocks = stocks.loc[stocks["series"].isin(STOCK_SERIES), ["period", "series", "value"]]
    prices = prices.loc[prices["series"].isin(PRICE_SERIES), ["period", "series", "value"]]
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stocks.rename(columns={"period": "date", "series": "series_id", "value": "value_kbbl"}).to_csv(RAW_STOCKS, index=False)
    prices.rename(columns={"period": "date", "series": "series_id", "value": "value_usd_bbl"}).to_csv(RAW_PRICES, index=False)
    print(f"Wrote {len(stocks)} stock rows to {RAW_STOCKS} and {len(prices)} price rows to {RAW_PRICES}")


# --------------------------------------------------------------------------- #
# Transformation
# --------------------------------------------------------------------------- #
def weekly_prices(daily: pd.DataFrame) -> pd.DataFrame:
    """Mean of the daily spot prices from Saturday to Friday, labelled with the Friday date."""
    daily = daily.assign(date=pd.to_datetime(daily["date"]),
                         value_usd_bbl=pd.to_numeric(daily["value_usd_bbl"], errors="raise"))
    columns = {}
    for series_id, column in PRICE_SERIES.items():
        series = daily.loc[daily["series_id"] == series_id].set_index("date")["value_usd_bbl"].sort_index()
        weekly = series.resample("W-FRI", label="right", closed="right").agg(["mean", "count"])
        columns[column] = weekly["mean"]
        if series_id == "RBRTE":
            columns["brent_trading_days"] = weekly["count"]
    frame = pd.DataFrame(columns)
    frame.index = frame.index.strftime("%Y-%m-%d")
    return frame.rename_axis("date").reset_index()


def transform(stocks_path: Path = RAW_STOCKS, prices_path: Path = RAW_PRICES) -> dict[str, pd.DataFrame]:
    """Turn the raw extracts into the three record-level datasets."""
    stocks = pd.read_csv(stocks_path, dtype={"date": str, "series_id": str}, keep_default_na=False, na_values=[""])
    prices = pd.read_csv(prices_path, dtype={"date": str, "series_id": str}, keep_default_na=False, na_values=[""])
    stocks = stocks.loc[stocks["date"].between(FIRST_DATE, LAST_DATE)].copy()
    stocks["stock_mbbl"] = pd.to_numeric(stocks["value_kbbl"], errors="raise") / 1000.0
    wide = stocks.pivot(index="date", columns="series_id", values="stock_mbbl")
    missing = [s for s in STOCK_SERIES if s not in wide]
    if missing:
        raise ValueError(f"Raw stocks lack the series {missing}")
    gap = (wide["WCESTUS1"] + wide["WCSSTUS1"] - wide[TOTAL_CRUDE_SERIES]).abs().max()
    if gap > 0.01:
        raise ValueError(f"Commercial crude plus the SPR differs from total crude stocks by {gap:.3f} million barrels")

    weekly = weekly_prices(prices)
    product = stocks.loc[stocks["series_id"].isin(PRODUCT_SERIES), ["date", "series_id", "stock_mbbl"]]
    product = product.assign(product=product["series_id"].map(PRODUCT_SERIES)).merge(weekly, on="date", how="left")
    buffer = stocks.loc[stocks["series_id"].isin(BUFFER_SERIES), ["date", "series_id", "stock_mbbl"]]
    buffer = buffer.assign(stock_type=buffer["series_id"].map(BUFFER_SERIES))
    regional = stocks.loc[stocks["series_id"].isin(REGIONAL_SERIES), ["date", "series_id", "stock_mbbl"]]
    regional = regional.assign(product=regional["series_id"].map(lambda s: REGIONAL_SERIES[s][0]),
                               region=regional["series_id"].map(lambda s: REGIONAL_SERIES[s][1]))
    return {"product_stocks": product, "crude_buffer": buffer, "regional_stocks": regional}


def week_of_year(dates: pd.Series) -> pd.Series:
    """ISO week of the year, with week 53 (only 1 January 2021 in this window) counted as week 52."""
    week = pd.to_datetime(dates).dt.isocalendar().week.astype("int64")
    return week.where(week < 53, 52)


def period_of(dates: pd.Series) -> pd.Series:
    labels = pd.Series(pd.NA, index=dates.index, dtype="object")
    for label, start, end in PERIODS:
        labels[dates.between(start, end)] = label
    return labels


def add_reference(frame: pd.DataFrame) -> pd.DataFrame:
    """Add the 2019-2025 minimum, mean and maximum for the same series and week, the deviation and position."""
    reference = frame.loc[frame["year"].between(*REFERENCE_YEARS)]
    stats = (reference.groupby(["series_id", "week_of_year"])["stock_mbbl"]
             .agg(ref_min_mbbl="min", ref_mean_mbbl="mean", ref_max_mbbl="max").reset_index())
    frame = frame.drop(columns=[c for c in stats.columns if c.startswith("ref_")], errors="ignore")
    frame = frame.merge(stats, on=["series_id", "week_of_year"], how="left")
    frame["deviation_pct"] = (frame["stock_mbbl"] / frame["ref_mean_mbbl"] - 1.0) * 100.0
    frame["position"] = np.select(
        [frame["stock_mbbl"] < frame["ref_min_mbbl"], frame["stock_mbbl"] > frame["ref_max_mbbl"]],
        [POSITIONS[0], POSITIONS[2]], default=POSITIONS[1])
    return frame


def derive(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Recompute every derived column of one dataset from its base columns."""
    frame = frame.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="raise").dt.strftime("%Y-%m-%d")
    frame["year"] = frame["date"].str[:4].astype("int64")
    frame["period"] = period_of(frame["date"])
    if name in ("product_stocks", "regional_stocks"):
        frame["week_of_year"] = week_of_year(frame["date"])
        frame = add_reference(frame)
    return tidy(name, frame)


def tidy(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Order the columns and rows consistently and fix the column types."""
    spec = COLUMNS[name]
    frame = frame[list(spec)].copy()
    for column, kind in spec.items():
        if kind == "int":
            frame[column] = pd.to_numeric(frame[column], errors="raise").astype("int64")
        elif kind == "float":
            # Rounding to nine decimals keeps the CSV round trip exact, so the processed output rebuilt
            # from the sample is identical to the sample.
            frame[column] = pd.to_numeric(frame[column], errors="raise").astype("float64").round(9)
        elif kind == "date":
            frame[column] = pd.to_datetime(frame[column], errors="raise").dt.strftime("%Y-%m-%d")
        else:
            frame[column] = frame[column].astype(str)
    return frame.sort_values(KEY).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate(name: str, frame: pd.DataFrame) -> None:
    """Stop the pipeline if a dataset breaks a documented expectation."""
    spec = COLUMNS[name]
    missing = [c for c in spec if c not in frame.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}")
    if frame.duplicated(KEY).any():
        raise ValueError(f"{name}: duplicate (date, series_id) keys")
    if frame[list(spec)].isna().any().any():
        raise ValueError(f"{name}: missing values in {frame.columns[frame.isna().any()].tolist()}")
    dates = pd.to_datetime(frame["date"], errors="raise")
    if dates.min() < pd.Timestamp(FIRST_DATE) or dates.max() > pd.Timestamp(LAST_DATE):
        raise ValueError(f"{name}: dates outside {FIRST_DATE} to {LAST_DATE}")
    if not (dates.dt.dayofweek == 4).all():
        raise ValueError(f"{name}: every date must be a Friday (EIA week-ending date)")
    if not frame["period"].isin(PERIOD_LABELS).all():
        raise ValueError(f"{name}: unknown period labels")
    expected_series = {"product_stocks": PRODUCT_SERIES, "crude_buffer": BUFFER_SERIES,
                       "regional_stocks": REGIONAL_SERIES}[name]
    if set(frame["series_id"]) != set(expected_series):
        raise ValueError(f"{name}: series {sorted(set(frame['series_id']) ^ set(expected_series))} unexpected or missing")
    counts = frame.groupby("series_id").size()
    if not (counts == WEEKS).all():
        raise ValueError(f"{name}: expected {WEEKS} weeks for every series, found {counts.to_dict()}")
    if (frame["stock_mbbl"] <= 0).any():
        raise ValueError(f"{name}: stocks must be positive")
    for series_id, (low, high) in STOCK_RANGE_MBBL.items():
        values = frame.loc[frame["series_id"] == series_id, "stock_mbbl"]
        if not values.between(low, high).all():
            raise ValueError(f"{name}: {series_id} outside the plausible range {low}-{high} million barrels")
    if name == "product_stocks":
        if not frame["brent_usd_bbl"].between(0, 250).all() or not frame["wti_usd_bbl"].between(-50, 250).all():
            raise ValueError("product_stocks: weekly spot prices outside the plausible range")
        if not frame["brent_trading_days"].between(1, 5).all():
            raise ValueError("product_stocks: every week needs between one and five Brent trading days")
        if not frame["product"].isin(PRODUCT_SERIES.values()).all():
            raise ValueError("product_stocks: unknown product")
    if name == "crude_buffer" and not frame["stock_type"].isin(BUFFER_SERIES.values()).all():
        raise ValueError("crude_buffer: unknown stock type")
    if name == "regional_stocks":
        if not frame["region"].isin(REGIONS).all() or not frame["product"].isin(REGIONAL_PRODUCTS).all():
            raise ValueError("regional_stocks: unknown region or product")
    if "position" in frame and not frame["position"].isin(POSITIONS).all():
        raise ValueError(f"{name}: unknown position label")
    if "deviation_pct" in frame and not frame["deviation_pct"].between(-90, 200).all():
        raise ValueError(f"{name}: deviation outside -90 to 200 percent")


def validate_together(frames: dict[str, pd.DataFrame]) -> None:
    """Checks across datasets: the five regions add up to the national total for each product."""
    national = frames["product_stocks"].set_index(["date", "series_id"])["stock_mbbl"]
    regional = frames["regional_stocks"].groupby(["date", "product"])["stock_mbbl"].sum()
    for product, series_id in NATIONAL_FOR_PRODUCT.items():
        total = national.xs(series_id, level="series_id")
        parts = regional.xs(product, level="product")
        gap = (parts - total).abs().max()
        if gap > 0.05:
            raise ValueError(f"The five PADD regions differ from the national {product} total by {gap:.3f} "
                             "million barrels")


def read_dataset(path: Path) -> pd.DataFrame:
    """Read a dataset CSV keeping identifiers exactly (only empty fields count as missing)."""
    return pd.read_csv(path, dtype={"date": str, "series_id": str, "product": str, "stock_type": str,
                                    "region": str, "position": str, "period": str},
                       keep_default_na=False, na_values=[""])


def load(name: str, path: Path) -> pd.DataFrame:
    return tidy(name, read_dataset(path))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--acquire", action="store_true",
                        help="Download raw data from the EIA API v2 into data/raw/ and stop (needs EIA_API_KEY)")
    parser.add_argument("--from-notebook-data", type=Path, metavar="FOLDER",
                        help="Build data/raw/ from the CSV extracts written by the acquisition notebooks and stop")
    parser.add_argument("--update-sample", action="store_true",
                        help="After a live transform, also copy the processed datasets to the sample files")
    parser.add_argument("--validate", action="store_true", help="Validate the processed datasets and stop")
    args = parser.parse_args()
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"

    if args.acquire or args.from_notebook_data:
        if sample_mode:
            parser.error("Unset DASHBOARD_SAMPLE_MODE before refreshing raw data")
        acquire() if args.acquire else extract_from_notebook_data(args.from_notebook_data)
        return
    if args.validate:
        frames = {name: load(name, processed) for name, (_, processed) in DATASETS.items()}
        for name, frame in frames.items():
            validate(name, frame)
        validate_together(frames)
        print("Processed datasets valid")
        return

    if sample_mode:
        frames = {name: derive(name, read_dataset(sample)) for name, (sample, _) in DATASETS.items()}
    else:
        if not (RAW_STOCKS.exists() and RAW_PRICES.exists()):
            acquire()
        frames = {name: derive(name, frame) for name, frame in transform().items()}
    for name, frame in frames.items():
        validate(name, frame)
    validate_together(frames)
    for name, frame in frames.items():
        processed = DATASETS[name][1]
        processed.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(processed, index=False)
        print(f"Validated and wrote {len(frame)} rows to {processed.relative_to(ROOT)}")
        if args.update_sample and not sample_mode:
            shutil.copyfile(processed, DATASETS[name][0])
            print(f"Copied the validated dataset to {DATASETS[name][0].relative_to(ROOT)}")


if __name__ == "__main__":
    main()
