"""Build, derive and validate the three datasets of the military drone supply dashboard.

The whole data pipeline lives in this module so that its lineage can be inspected:

* ``extract_from_notebook_data()`` reads the CSV extracts written by the acquisition notebooks
  (``sipri_drone_deals.csv``, ``sipri_drone_deliveries_by_year.csv`` and ``oryx_items.csv``), keeps the
  records used by the dashboard and writes the three record-level datasets.  The submitted snapshot
  was built this way from the SIPRI export and the Oryx pages retrieved on 8 October 2026.  SIPRI
  offers a manual export only, so there is no automatic download.
* ``derive()`` adds the derived columns (drone type, block of years, the "also in SIPRI deliveries"
  flag) and rebuilds the platform match table from the two other datasets.
* ``validate()`` checks every dataset against the documented contract and stops the pipeline
  (raises ``ValueError``) when an expectation is broken.

Offline mode (``DASHBOARD_SAMPLE_MODE=1``) reads only the three sample files, re-derives and validates
them, and writes the three processed files.  Presentation lives in ``views.py`` and derived analysis
lives in ``analysis.py``.
"""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# dataset id -> (sample file, processed output)
DATASETS = {
    "sipri_deliveries": (DATA / "sipri_deliveries_sample.csv", DATA / "sipri_deliveries.csv"),
    "oryx_drone_losses": (DATA / "oryx_drone_losses_sample.csv", DATA / "oryx_drone_losses.csv"),
    "platform_match": (DATA / "platform_match_sample.csv", DATA / "platform_match.csv"),
}

FIRST_YEAR, LAST_YEAR = 2010, 2025
WAR_YEARS = (2022, 2025)
BLOCKS = [("2010-2014", 2010, 2014), ("2015-2019", 2015, 2019), ("2020-2025", 2020, 2025)]
BLOCK_LABELS = [label for label, _, _ in BLOCKS]

# SIPRI weapon description -> drone type used by the dashboard.  "(armed) reconnaissance" drones and the
# maritime patrol and light-aircraft drones are kept with reconnaissance, as SIPRI's own wording suggests.
DRONE_TYPES = {
    "armed drone": "Armed",
    "reconnaissance drone": "Reconnaissance",
    "(armed) reconnaissance drone": "Reconnaissance",
    "armed reconnaissance drone": "Reconnaissance",
    "maritime patrol drone": "Reconnaissance",
    "light aircraft/reconnaissance drone": "Reconnaissance",
    "loitering munition": "Loitering munition",
    "one-way attack drone": "One-way attack",
}
TYPE_ORDER = ["Reconnaissance", "Armed", "Loitering munition", "One-way attack"]

ORYX_SIDES = ["Russia", "Ukraine"]
ORYX_CATEGORY = "Unmanned Combat Aerial Vehicles"
# Category totals printed in the Oryx headers on 8 October 2026, used as a check of the item rows.
ORYX_HEADER_TOTALS = {"Russia": 25, "Ukraine": 29}

# Hand-made match table between a SIPRI deal and an Oryx system.  Each entry names the SIPRI supplier,
# recipient and designation (and, when needed, the deal) and the Oryx side and system.
MATCHES = [
    {"platform": "Bayraktar TB2", "supplier": "Turkiye", "recipient": "Ukraine",
     "sipri_designation": "Bayraktar TB-2", "deal_row_ids": None,
     "oryx_side": "Ukraine", "oryx_system": "Bayraktar TB2",
     "match_basis": "Same designation in both sources (SIPRI writes TB-2, Oryx TB2)"},
    {"platform": "Mohajer-6", "supplier": "Iran", "recipient": "Russia",
     "sipri_designation": "Mohajer-6", "deal_row_ids": None,
     "oryx_side": "Russia", "oryx_system": "Mohajer-6",
     "match_basis": "Same designation in both sources"},
    {"platform": "Searcher-2 / Forpost", "supplier": "Israel", "recipient": "Russia",
     "sipri_designation": "Searcher", "deal_row_ids": ["SIPRI-008446"],
     "oryx_side": "Russia", "oryx_system": "Forpost-RU",
     "match_basis": "SIPRI comment on this deal: Searcher-2 version, assembled/produced in Russia, "
                    "Russian designation Forpost"},
]
MATCH_ORDER = [m["platform"] for m in MATCHES]

COLUMNS = {
    "sipri_deliveries": ["deal_row_id", "supplier", "recipient", "weapon_designation", "weapon_description",
                         "drone_type", "order_year", "delivery_year", "period_block", "units_allocated",
                         "tiv_allocated", "delivery_uncertain", "sipri_comment"],
    "oryx_drone_losses": ["side", "system", "origin_country", "status", "item_numbers", "n_items",
                          "also_in_sipri", "evidence_url"],
    "platform_match": ["platform", "supplier", "recipient", "sipri_designation", "oryx_system", "loss_side",
                       "first_delivery_year", "last_delivery_year", "delivered_units", "delivered_units_2022_2025",
                       "delivered_tiv", "delivery_uncertain", "documented_lost", "match_basis"],
}
KEYS = {
    "sipri_deliveries": ["deal_row_id", "delivery_year"],
    "oryx_drone_losses": ["side", "system", "status", "item_numbers"],
    "platform_match": ["platform"],
}
STRINGS = {"deal_row_id", "supplier", "recipient", "weapon_designation", "weapon_description", "drone_type",
           "period_block", "sipri_comment", "side", "system", "origin_country", "status", "item_numbers",
           "evidence_url", "platform", "sipri_designation", "oryx_system", "loss_side", "match_basis"}
BOOLEANS = {"delivery_uncertain", "also_in_sipri"}
INTEGERS = {"order_year", "delivery_year", "n_items", "first_delivery_year", "last_delivery_year",
            "documented_lost"}


# --------------------------------------------------------------------------- #
# Live mode: build the record-level datasets from the notebook extracts
# --------------------------------------------------------------------------- #
def extract_from_notebook_data(folder: Path) -> dict[str, pd.DataFrame]:
    """Read the notebook extracts and return the three datasets before derivation."""
    deals = pd.read_csv(folder / "sipri_drone_deals.csv", dtype=str, keep_default_na=False, na_values=[""])
    years = pd.read_csv(folder / "sipri_drone_deliveries_by_year.csv", dtype={"deal_row_id": str},
                        keep_default_na=False, na_values=[""])
    items = pd.read_csv(folder / "oryx_items.csv", dtype=str, keep_default_na=False, na_values=[""])

    flags = deals.set_index("deal_row_id")
    years = years.loc[years["delivery_year"].between(FIRST_YEAR, LAST_YEAR)].copy()
    years["delivery_uncertain"] = years["deal_row_id"].map(
        flags["Deliveries in the Year Range__uncertain_flag"].eq("?"))
    years["sipri_comment"] = years["deal_row_id"].map(flags["comments"])
    sipri = years[["deal_row_id", "supplier", "recipient", "weapon_designation", "weapon_description",
                   "order_year", "delivery_year", "units_allocated", "tiv_allocated", "delivery_uncertain",
                   "sipri_comment"]]

    drones = items.loc[items["is_drone_category"].str.lower().eq("true") & items["category"].eq(ORYX_CATEGORY)]
    oryx = drones[["side", "system", "origin_country", "status", "item_numbers", "n_items", "evidence_url"]].copy()
    oryx["n_items"] = oryx["n_items"].astype(int)
    return {"sipri_deliveries": sipri, "oryx_drone_losses": oryx}


# --------------------------------------------------------------------------- #
# Derived columns and the platform match table
# --------------------------------------------------------------------------- #
def block_of(years: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=years.index, dtype="string")
    for label, start, end in BLOCKS:
        out[years.between(start, end)] = label
    return out


def match_table(sipri: pd.DataFrame, oryx: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for m in MATCHES:
        deliveries = sipri.loc[(sipri["supplier"] == m["supplier"]) & (sipri["recipient"] == m["recipient"])
                               & (sipri["weapon_designation"] == m["sipri_designation"])]
        if m["deal_row_ids"]:
            deliveries = deliveries.loc[deliveries["deal_row_id"].isin(m["deal_row_ids"])]
        if deliveries.empty:
            raise ValueError(f"platform_match: no SIPRI deliveries found for {m['platform']}")
        war = deliveries.loc[deliveries["delivery_year"].between(*WAR_YEARS)]
        lost = oryx.loc[(oryx["side"] == m["oryx_side"]) & (oryx["system"] == m["oryx_system"]), "n_items"].sum()
        rows.append({
            "platform": m["platform"], "supplier": m["supplier"], "recipient": m["recipient"],
            "sipri_designation": m["sipri_designation"], "oryx_system": m["oryx_system"],
            "loss_side": m["oryx_side"],
            "first_delivery_year": int(deliveries["delivery_year"].min()),
            "last_delivery_year": int(deliveries["delivery_year"].max()),
            "delivered_units": round(float(deliveries["units_allocated"].sum()), 6),
            "delivered_units_2022_2025": round(float(war["units_allocated"].sum()), 6),
            "delivered_tiv": round(float(deliveries["tiv_allocated"].sum()), 6),
            "delivery_uncertain": bool(deliveries["delivery_uncertain"].any()),
            "documented_lost": int(lost), "match_basis": m["match_basis"],
        })
    return pd.DataFrame(rows, columns=COLUMNS["platform_match"])


def derive(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    sipri = frames["sipri_deliveries"].copy()
    sipri["drone_type"] = sipri["weapon_description"].map(DRONE_TYPES)
    sipri["period_block"] = block_of(sipri["delivery_year"])
    sipri = tidy("sipri_deliveries", sipri)

    oryx = frames["oryx_drone_losses"].copy()
    matched = {(m["oryx_side"], m["oryx_system"]) for m in MATCHES}
    oryx["also_in_sipri"] = [(s, n) in matched for s, n in zip(oryx["side"], oryx["system"])]
    oryx = tidy("oryx_drone_losses", oryx)

    match = tidy("platform_match", match_table(sipri, oryx))
    return {"sipri_deliveries": sipri, "oryx_drone_losses": oryx, "platform_match": match}


def tidy(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Fix column order, types and row order so that a rebuilt dataset equals its sample exactly."""
    frame = frame[COLUMNS[name]].copy()
    for column in frame.columns:
        if column in STRINGS:
            frame[column] = frame[column].astype("string")
        elif column in BOOLEANS:
            frame[column] = frame[column].map(
                lambda v: v if isinstance(v, bool) else str(v).strip().lower() == "true").astype(bool)
        elif column in INTEGERS:
            frame[column] = pd.to_numeric(frame[column]).astype("Int64")
        else:
            frame[column] = pd.to_numeric(frame[column]).astype(float)
    if name == "platform_match":
        frame["platform"] = pd.Categorical(frame["platform"], MATCH_ORDER, ordered=True)
        frame = frame.sort_values("platform")
        frame["platform"] = frame["platform"].astype("string")
    else:
        frame = frame.sort_values(KEYS[name])
    return frame.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate(name: str, frame: pd.DataFrame) -> None:
    problems = []
    missing = set(COLUMNS[name]) - set(frame.columns)
    if missing:
        raise ValueError(f"{name}: missing columns {sorted(missing)}")
    if frame.duplicated(KEYS[name]).any():
        problems.append(f"duplicate keys {KEYS[name]}")
    required = [c for c in COLUMNS[name] if c != "sipri_comment"]
    if frame[required].isna().any().any():
        problems.append("missing values in required columns")
    if name == "sipri_deliveries":
        if not frame["delivery_year"].between(FIRST_YEAR, LAST_YEAR).all():
            problems.append(f"delivery year outside {FIRST_YEAR}-{LAST_YEAR}")
        if (frame["units_allocated"] <= 0).any() or (frame["tiv_allocated"] < 0).any():
            problems.append("non-positive units or negative TIV")
        if frame["drone_type"].isna().any() or not frame["drone_type"].isin(TYPE_ORDER).all():
            problems.append("weapon description without a drone type")
        if (frame["order_year"] > frame["delivery_year"]).any():
            problems.append("order year after delivery year")
    if name == "oryx_drone_losses":
        if not frame["side"].isin(ORYX_SIDES).all() or (frame["n_items"] < 1).any():
            problems.append("unknown side or item count below 1")
        totals = frame.groupby("side")["n_items"].sum().to_dict()
        if totals != ORYX_HEADER_TOTALS:
            problems.append(f"item rows {totals} differ from the Oryx header totals {ORYX_HEADER_TOTALS}")
    if name == "platform_match":
        if (frame["delivered_units"] <= 0).any() or (frame["documented_lost"] < 1).any():
            problems.append("a matched platform without deliveries or documented losses")
        if (frame["delivered_units_2022_2025"] > frame["delivered_units"]).any():
            problems.append("2022-2025 deliveries exceed all deliveries")
    if problems:
        raise ValueError(f"{name}: " + "; ".join(problems))


def validate_together(frames: dict[str, pd.DataFrame]) -> None:
    """The platform match table must equal the table rebuilt from the two other datasets."""
    rebuilt = tidy("platform_match", match_table(frames["sipri_deliveries"], frames["oryx_drone_losses"]))
    pd.testing.assert_frame_equal(rebuilt, frames["platform_match"], check_exact=False, rtol=1e-9)


# --------------------------------------------------------------------------- #
# Reading and the command line
# --------------------------------------------------------------------------- #
def read_dataset(name: str, path: Path) -> pd.DataFrame:
    """Read a dataset CSV keeping identifiers exactly (only empty fields count as missing)."""
    frame = pd.read_csv(path, dtype={c: str for c in STRINGS}, keep_default_na=False, na_values=[""])
    return tidy(name, frame)


def load(name: str, path: Path) -> pd.DataFrame:
    return read_dataset(name, path)


def write(frames: dict[str, pd.DataFrame], copy_to_sample: bool = False) -> None:
    for name, frame in frames.items():
        validate(name, frame)
    validate_together(frames)
    for name, frame in frames.items():
        processed = DATASETS[name][1]
        processed.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(processed, index=False)
        print(f"Validated and wrote {len(frame)} rows to {processed.relative_to(ROOT)}")
        if copy_to_sample:
            shutil.copyfile(processed, DATASETS[name][0])
            print(f"Copied the validated dataset to {DATASETS[name][0].relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from-notebook-data", type=Path, metavar="FOLDER",
                        help="Build the datasets from the CSV extracts written by the acquisition notebooks")
    parser.add_argument("--update-sample", action="store_true",
                        help="With --from-notebook-data, also copy the processed datasets to the sample files")
    parser.add_argument("--validate", action="store_true", help="Validate the processed datasets and stop")
    args = parser.parse_args()
    sample_mode = os.getenv("DASHBOARD_SAMPLE_MODE", "0") == "1"

    if args.validate:
        frames = {name: load(name, processed) for name, (_, processed) in DATASETS.items()}
        for name, frame in frames.items():
            validate(name, frame)
        validate_together(frames)
        print("Processed datasets valid")
        return
    if args.from_notebook_data:
        if sample_mode:
            parser.error("Unset DASHBOARD_SAMPLE_MODE before rebuilding from the notebook extracts")
        write(derive(extract_from_notebook_data(args.from_notebook_data)), copy_to_sample=args.update_sample)
        return
    # Offline (and default) mode: rebuild every processed file from the bundled samples.
    frames = {name: read_dataset(name, sample) for name, (sample, _) in DATASETS.items()}
    write(derive(frames))


if __name__ == "__main__":
    main()
