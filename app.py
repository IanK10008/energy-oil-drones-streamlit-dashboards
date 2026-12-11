"""Three dashboards from UTS 36104 Assignment 2 Part C as one multipage Streamlit app.

Run from this folder:  streamlit run app.py
Offline with the bundled samples:  set DASHBOARD_SAMPLE_MODE=1 first.

Each page is the dashboard's own app.py in dashboards/<name>/. The page code is the submitted code with
one change: the package `src` carries a unique name in each dashboard (wdi_src, oil_src, drone_src), so
the three dashboards can be imported in one process.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
DASHBOARDS = ROOT / "dashboards"

# Each dashboard imports its own package (for example `from wdi_src.views import ...`).
for folder in ("wdi_energy_digital", "us_oil_inventories", "drone_supply_battlefield"):
    path = str(DASHBOARDS / folder)
    if path not in sys.path:
        sys.path.insert(0, path)

st.set_page_config(page_title="Data dashboards", layout="wide")

PAGES = [
    st.Page("home.py", title="Overview", default=True),
    st.Page("dashboards/wdi_energy_digital/app.py", title="Energy transition and digital growth",
            url_path="wdi-energy-digital"),
    st.Page("dashboards/us_oil_inventories/app.py", title="United States oil inventories",
            url_path="oil-inventories"),
    st.Page("dashboards/drone_supply_battlefield/app.py", title="Military drones: supply and losses",
            url_path="military-drones"),
]

# ---------------------------------------------------------------------------------------------------------
# Settings of each page are kept when a reader moves to another page and comes back.
# Streamlit clears the widget values of a page when the reader opens another page, and the three dashboards
# reuse some keys (for example v3_year is a slider in one dashboard and a select box in another).
# So after every run of a page its settings are copied into a store under that page. When the reader opens
# a page, the values left by the previous page are removed and the stored settings of the opened page are
# put back before its widgets are drawn.
# ---------------------------------------------------------------------------------------------------------
_STORE = "_dashboard_settings"
_CURRENT = "_dashboard_page"
_OUTPUT_ENDINGS = ("_download", "_toggle", "_clear", "_select_all")


def _is_output_widget(key: str, value: object) -> bool:
    """Charts, tables, buttons and downloads. Streamlit does not allow a value to be set for them."""
    if "_chart" in key or key.endswith(_OUTPUT_ENDINGS) or key.startswith("v2_rank_"):
        return True
    try:  # a chart or table that reports a click holds a mapping with a "selection" entry
        return "selection" in value  # type: ignore[operator]
    except TypeError:
        return False


def _open_page(page: str) -> None:
    state = st.session_state
    store = state.setdefault(_STORE, {})
    previous = state.get(_CURRENT)
    if previous == page:
        return
    for key in store.get(previous, {}):  # values the previous page left behind
        if key in state:
            del state[key]
    for key, value in store.get(page, {}).items():
        state[key] = value
    state[_CURRENT] = page


def _save_page(page: str) -> None:
    state = st.session_state
    state[_STORE][page] = {key: state[key] for key in list(state.keys())
                           if key not in (_STORE, _CURRENT) and not _is_output_widget(key, state[key])}


page = st.navigation(PAGES, position="top")
_open_page(page.url_path)
page.run()
_save_page(page.url_path)
