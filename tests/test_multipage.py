"""Checks for the multipage app.

1. Every page opens without an exception.
2. Settings of a page are kept when the reader moves to another page and comes back.
3. Every dashboard rebuilds its processed files from the samples (oil and drone byte for byte, energy within 1e-8
   relative), the step the course checker ran.
4. The tests of each dashboard still pass.
"""
from __future__ import annotations

import filecmp
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "wdi_energy_digital": ("dashboards/wdi_energy_digital/app.py", "wdi_src"),
    "us_oil_inventories": ("dashboards/us_oil_inventories/app.py", "oil_src"),
    "drone_supply_battlefield": ("dashboards/drone_supply_battlefield/app.py", "drone_src"),
}
SAMPLE_ROUNDED = {"wdi_energy_digital"}


@pytest.fixture(autouse=True)
def sample_mode(monkeypatch):
    monkeypatch.setenv("DASHBOARD_SAMPLE_MODE", "1")


def multipage() -> AppTest:
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()


def test_every_page_opens() -> None:
    app = multipage()
    assert not app.exception
    for name, (path, _) in PAGES.items():
        app.switch_page(path).run()
        assert not app.exception, name


def test_settings_are_kept_between_pages() -> None:
    app = multipage().switch_page(PAGES["us_oil_inventories"][0]).run()
    product = app.selectbox(key="v1_product")
    choice = [o for o in product.options if o != product.value][0]
    product.set_value(choice).run()
    oil_year = app.selectbox(key="v3_year").value

    app.switch_page(PAGES["wdi_energy_digital"][0]).run()  # v3_year is a slider on this page
    assert not app.exception
    wdi_year = app.slider(key="v3_year")
    wdi_year.set_value(wdi_year.min if wdi_year.value != wdi_year.min else wdi_year.max).run()
    chosen_wdi_year = app.slider(key="v3_year").value

    app.switch_page(PAGES["us_oil_inventories"][0]).run()
    assert not app.exception
    assert app.selectbox(key="v1_product").value == choice
    assert app.selectbox(key="v3_year").value == oil_year

    app.switch_page(PAGES["wdi_energy_digital"][0]).run()
    assert not app.exception
    assert app.slider(key="v3_year").value == chosen_wdi_year


@pytest.mark.parametrize("name", list(PAGES))
def test_processed_files_rebuild_exactly(name: str, tmp_path: Path) -> None:
    source = ROOT / "dashboards" / name
    copy = tmp_path / name
    shutil.copytree(source, copy, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    processed = [p for p in (copy / "data").glob("*.csv") if p.name != "sample.csv" and not p.stem.endswith("_sample")]
    assert processed
    for path in processed:
        path.unlink()
    env = {**os.environ, "DASHBOARD_SAMPLE_MODE": "1"}
    subprocess.run([sys.executable, "-m", f"{PAGES[name][1]}.data"], cwd=copy, env=env, check=True, timeout=60)
    for path in processed:
        committed = source / "data" / path.name
        if name in SAMPLE_ROUNDED:
            # The bundled sample.csv rounds some values to about ten significant digits while processed.csv keeps full precision.
            # The rebuilt file therefore matches in every row and column, and in value to within 1e-8 relative.
            pd.testing.assert_frame_equal(pd.read_csv(path), pd.read_csv(committed),
                                          check_exact=False, rtol=1e-8, atol=1e-8)
        else:
            assert filecmp.cmp(path, committed, shallow=False), path.name


@pytest.mark.parametrize("name", list(PAGES))
def test_dashboard_tests_pass(name: str) -> None:
    env = {**os.environ, "DASHBOARD_SAMPLE_MODE": "1"}
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                            cwd=ROOT / "dashboards" / name, env=env, capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout[-2000:]
