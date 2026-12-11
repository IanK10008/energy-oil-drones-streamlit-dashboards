from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from drone_src.data import DATASETS, derive, load, read_dataset, validate, validate_together


ROOT = Path(__file__).resolve().parents[1]


def run_app(monkeypatch) -> AppTest:
    monkeypatch.setenv("DASHBOARD_SAMPLE_MODE", "1")
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()


def test_samples_are_valid_and_rebuild_exactly() -> None:
    samples = {name: read_dataset(name, sample) for name, (sample, _) in DATASETS.items()}
    frames = derive(samples)
    for name, frame in frames.items():
        validate(name, frame)
        pd.testing.assert_frame_equal(frame, load(name, DATASETS[name][0]))
    validate_together(frames)


def test_key_numbers() -> None:
    sipri = load("sipri_deliveries", DATASETS["sipri_deliveries"][0])
    war = sipri.loc[sipri["recipient"].isin(["Russia", "Ukraine"]) & sipri["delivery_year"].between(2022, 2025)]
    totals = war.groupby("recipient")["tiv_allocated"].sum().round(1).to_dict()
    assert totals == {"Russia": 273.0, "Ukraine": 480.9}
    match = load("platform_match", DATASETS["platform_match"][0]).set_index("platform")
    assert match.loc["Bayraktar TB2", "delivered_units"] == 80
    assert match.loc["Bayraktar TB2", "documented_lost"] == 26


def test_app_renders_all_views(monkeypatch) -> None:
    app = run_app(monkeypatch)
    assert not app.exception
    keys = {getattr(node, "key", None) for node in app}
    for view in ("supplier_market", "war_flows", "documented_losses", "platform_match"):
        assert view in keys


def test_empty_states(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.multiselect(key="v1_suppliers").set_value([]).run()
    app.multiselect(key="v2_recipients").set_value([]).run()
    app.multiselect(key="v3_sides").set_value([]).run()
    app.multiselect(key="v4_platforms").set_value([]).run()
    assert not app.exception
    messages = " ".join(item.value for item in app.info)
    for text in ("Select at least one supplier.", "Select at least one recipient", "Select at least one side.",
                 "Select at least one platform."):
        assert text in messages


def test_every_control_runs(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.slider(key="v1_years").set_value((2010, 2014)).run()
    app.radio(key="v1_measure").set_value("Units delivered").run()
    app.slider(key="v2_years").set_value((2014, 2021)).run()
    app.multiselect(key="v3_sides").set_value(["Ukraine"]).run()
    app.multiselect(key="v4_platforms").set_value(["Mohajer-6"]).run()
    assert not app.exception
