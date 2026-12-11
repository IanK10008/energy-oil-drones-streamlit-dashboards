from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from wdi_src import analysis as an
from wdi_src.data import read_panel, tidy, validate


ROOT = Path(__file__).resolve().parents[1]


def run_app(monkeypatch) -> AppTest:
    monkeypatch.setenv("DASHBOARD_SAMPLE_MODE", "1")
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()


def test_sample_is_valid() -> None:
    validate(tidy(read_panel(ROOT / "data" / "sample.csv")))


def test_app_renders_all_views(monkeypatch) -> None:
    app = run_app(monkeypatch)
    assert not app.exception
    assert app.title[0].value.startswith("Energy transition and the digital/AI build-out")
    keys = {getattr(node, "key", None) for node in app}
    for view in ("transition_vs_digital", "ai_era_trends", "readiness_map", "lead_lag_check"):
        assert view in keys


def test_region_filter_empty_state(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.multiselect(key="v1_regions").set_value([]).run()
    assert not app.exception
    assert any("No countries match the selected regions." in item.value for item in app.info)


def test_every_control_runs(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.selectbox(key="v1_energy").set_value("Electricity use growth").run()
    app.selectbox(key="v1_digital").set_value("Secure Internet servers").run()
    app.selectbox(key="v2_digital").set_value("Internet users").run()
    app.slider(key="v2_years").set_value((2024, 2024)).run()
    app.selectbox(key="v3_measure").set_value("Coal share of electricity production").run()
    app.slider(key="v3_year").set_value(2024).run()
    app.selectbox(key="v4_energy").set_value("Electricity use growth").run()
    app.radio(key="v4_income").set_value("Yes").run()
    assert not app.exception


def test_single_region_with_few_countries(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.multiselect(key="v1_regions").set_value(["North America"]).run()
    assert not app.exception


def test_change_methods() -> None:
    panel = pd.DataFrame({
        "country_code": ["AAA", "AAA", "BBB", "BBB"], "year": [2015, 2021, 2015, 2021],
        "coal_share_pct": [40.0, 30.0, 0.0, 0.0],
        "electricity_kwh_per_capita": [100.0, 150.0, 0.0, 10.0],
    })
    coal = an.period_change(panel, "coal_share_pct", "reduction_pp", 2015, 2021)
    assert coal.to_dict() == {"AAA": 10.0}  # BBB has no coal power in either year
    growth = an.period_change(panel, "electricity_kwh_per_capita", "pct", 2015, 2021)
    assert growth.to_dict() == {"AAA": 50.0}  # a zero base cannot give a % change
