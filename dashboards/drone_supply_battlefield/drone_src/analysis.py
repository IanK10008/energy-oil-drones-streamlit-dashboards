"""Derived measures used by the views: supplier shares, concentration, flows and type mix.

All functions take record-level data and return small tables, so the views stay free of arithmetic."""

from __future__ import annotations

import pandas as pd

from drone_src.data import BLOCKS, TYPE_ORDER

# The five largest suppliers by delivered TIV in 2010-2025 keep their own colour in every view.
MAIN_SUPPLIERS = ["United States", "Israel", "China", "Turkiye", "Iran"]
OTHER = "Other suppliers"
MEASURES = {"SIPRI TIV (millions)": "tiv_allocated", "Units delivered": "units_allocated"}


def supplier_group(suppliers: pd.Series) -> pd.Series:
    return suppliers.where(suppliers.isin(MAIN_SUPPLIERS), OTHER)


def hhi(values: pd.Series) -> float:
    """Herfindahl-Hirschman index of the shares in %, from 0 (many equal suppliers) to 10,000 (one supplier)."""
    total = values.sum()
    if total <= 0:
        return float("nan")
    return float(((values / total * 100) ** 2).sum())


def concentration(frame: pd.DataFrame, first: int, last: int) -> dict:
    """Concentration of delivered TIV among all suppliers of the records given (years first to last)."""
    by_supplier = frame.groupby("supplier")["tiv_allocated"].sum().sort_values(ascending=False)
    total = by_supplier.sum()
    years = last - first + 1
    return {
        "total": float(total),
        "suppliers": int((by_supplier > 0).sum()),
        "recipients": int(frame.loc[frame["tiv_allocated"] > 0, "recipient"].nunique()),
        "top3_share": float(by_supplier.head(3).sum() / total * 100) if total else float("nan"),
        "top3": list(by_supplier.head(3).index),
        "hhi": hhi(by_supplier),
        "per_year": float(total / years) if years else float("nan"),
        "years": years,
    }


MAX_SPLIT = 8  # up to this many suppliers in the selection, every supplier gets its own band


BAND_SHARE = 5.0  # a supplier with at least this share (%) of the selection keeps its own band


def split_suppliers(frame: pd.DataFrame, measure: str = "tiv_allocated") -> list[str]:
    """Suppliers shown as their own band.

    Eight or fewer selected: all of them. Otherwise the five main suppliers present, plus any other supplier
    with at least BAND_SHARE % of the selection's total (largest first, up to MAX_SPLIT bands in all)."""
    present = sorted(frame["supplier"].unique())
    if len(present) <= MAX_SPLIT:
        return present
    main = [s for s in MAIN_SUPPLIERS if s in present]
    by = frame.groupby("supplier")[measure].sum()
    total = by.sum()
    big = by[~by.index.isin(main)].sort_values(ascending=False) if total else by.iloc[0:0]
    extra = [s for s, v in big.items() if v / total * 100 >= BAND_SHARE][:MAX_SPLIT - len(main)]
    return main + extra


def annual_by_group(frame: pd.DataFrame, measure: str, first: int, last: int) -> pd.DataFrame:
    """Delivered TIV or units per year and supplier band, with zero for years without deliveries.

    Few suppliers selected: one band each. Many selected: the five main suppliers and "Other suppliers"."""
    split = split_suppliers(frame, measure)
    group = frame["supplier"].where(frame["supplier"].isin(split), OTHER)
    grouped = (frame.assign(group=group)
               .pivot_table(index="delivery_year", columns="group", values=measure, aggfunc="sum", fill_value=0))
    extras = sorted(g for g in grouped.columns if g not in MAIN_SUPPLIERS and g != OTHER)
    order = [g for g in [*MAIN_SUPPLIERS, *extras, OTHER] if g in grouped.columns]
    return grouped.reindex(index=range(first, last + 1), columns=order, fill_value=0)


def supplier_table(selected: pd.DataFrame, all_suppliers: pd.DataFrame) -> pd.DataFrame:
    """TIV, units and share of all suppliers' TIV for each selected supplier, in the selected years."""
    total = all_suppliers["tiv_allocated"].sum()
    table = (selected.groupby("supplier")
             .agg(tiv=("tiv_allocated", "sum"), units=("units_allocated", "sum"),
                  recipients=("recipient", "nunique"))
             .sort_values("tiv", ascending=False).reset_index())
    table["share"] = table["tiv"] / total * 100 if total else float("nan")
    return table.rename(columns={"supplier": "Supplier", "tiv": "SIPRI TIV (millions)", "units": "Units",
                                 "recipients": "Recipients", "share": "Share of all suppliers' TIV (%)"})


def block_shares(frame: pd.DataFrame) -> pd.DataFrame:
    """Share (%) of each main supplier in delivered TIV for each block of years that the records cover."""
    rows = {}
    for label, start, end in BLOCKS:
        part = frame.loc[frame["delivery_year"].between(start, end)]
        if part.empty:
            continue
        by = part.groupby(supplier_group(part["supplier"]))["tiv_allocated"].sum()
        rows[label] = by / by.sum() * 100
    return pd.DataFrame(rows).reindex([*MAIN_SUPPLIERS, OTHER]).fillna(0.0)


def flows(frame: pd.DataFrame, top_suppliers: int = 7) -> pd.DataFrame:
    """Supplier -> recipient TIV, with the smaller suppliers of the selection grouped."""
    by_supplier = frame.groupby("supplier")["tiv_allocated"].sum().sort_values(ascending=False)
    keep = set(by_supplier.head(top_suppliers).index)
    out = frame.assign(source=frame["supplier"].where(frame["supplier"].isin(keep), OTHER))
    return (out.groupby(["source", "recipient"], as_index=False)
            .agg(tiv=("tiv_allocated", "sum"), units=("units_allocated", "sum"))
            .sort_values("tiv", ascending=False))


def recipient_mix(frame: pd.DataFrame) -> pd.DataFrame:
    """Each recipient's delivered TIV and the share from each supplier, largest first."""
    table = frame.pivot_table(index="recipient", columns="supplier", values="tiv_allocated", aggfunc="sum",
                              fill_value=0)
    total = table.sum(axis=1)
    return table.loc[total.sort_values(ascending=False).index], total.sort_values(ascending=False)


def type_shares(frame: pd.DataFrame, measure: str) -> pd.Series:
    by = frame.groupby("drone_type")[measure].sum().reindex(TYPE_ORDER).fillna(0)
    return by / by.sum() * 100 if by.sum() else by
