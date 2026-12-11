from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from oil_src import analysis as an
from oil_src.data import DATASETS, derive, load, read_dataset, validate, validate_together


ROOT = Path(__file__).resolve().parents[1]


def run_app(monkeypatch) -> AppTest:
    monkeypatch.setenv("DASHBOARD_SAMPLE_MODE", "1")
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()


def test_samples_are_valid_and_rebuild_exactly() -> None:
    frames = {}
    for name, (sample, _) in DATASETS.items():
        frames[name] = derive(name, read_dataset(sample))
        validate(name, frames[name])
        pd.testing.assert_frame_equal(frames[name], load(name, sample))
    validate_together(frames)


def test_app_renders_all_views(monkeypatch) -> None:
    app = run_app(monkeypatch)
    assert not app.exception
    assert app.title[0].value.startswith("United States oil inventories as a shock absorber")
    keys = {getattr(node, "key", None) for node in app}
    for view in ("stocks_vs_range", "crude_buffer", "stock_position_price", "regional_stocks", "regional_barrels"):
        assert view in keys


def test_empty_states(monkeypatch) -> None:
    app = run_app(monkeypatch)
    # A one-day range on a Monday matches no week-ending (Friday) date, so the weeks shown are empty.
    app.date_input(key="v3_dates").set_value((pd.Timestamp("2020-01-06").date(), pd.Timestamp("2020-01-06").date())).run()
    app.multiselect(key="v4_regions").set_value([]).run()
    assert not app.exception
    messages = " ".join(item.value for item in app.info)
    assert "No weeks lie between the selected dates." in messages
    assert "No regions match the selection." in messages
    app.date_input(key="v4_dates").set_value((pd.Timestamp("2020-01-06").date(), pd.Timestamp("2020-01-06").date())).run()
    assert not app.exception
    assert sum("No weeks lie between the selected dates." in item.value for item in app.info) == 2


def test_barrel_view_has_its_own_filters(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.selectbox(key="v4_year").set_value("2020").run()
    assert app.selectbox(key="v4b_year").value == "All weeks (2019-2026)"
    app.date_input(key="v4b_dates").set_value((pd.Timestamp("2020-01-06").date(), pd.Timestamp("2020-01-06").date())).run()
    assert not app.exception
    assert any("No weeks lie between the selected dates." in item.value for item in app.info)
    app.multiselect(key="v4b_regions").set_value([]).run()
    assert not app.exception
    assert app.selectbox(key="v4_year").value == "2020"


def test_every_control_runs(monkeypatch) -> None:
    app = run_app(monkeypatch)
    app.selectbox(key="v1_product").set_value("Cushing crude oil").run()
    app.selectbox(key="v1_year").set_value("2020").run()
    assert app.date_input(key="v1_dates").value == (pd.Timestamp("2020-01-01").date(), pd.Timestamp("2020-12-31").date())
    app.date_input(key="v1_dates").set_value((pd.Timestamp("2025-07-06").date(), pd.Timestamp("2026-07-08").date())).run()
    assert app.selectbox(key="v1_year").value == "Other weeks (set by the dates or the event periods)"
    app.slider(key="v2_dates").set_value((pd.Timestamp("2026-01-02").date(), pd.Timestamp("2026-09-25").date())).run()
    app.selectbox(key="v3_product").set_value("Kerosene-type jet fuel").run()
    app.selectbox(key="v3_year").set_value("2020").run()
    assert app.date_input(key="v3_dates").value == (pd.Timestamp("2020-01-01").date(), pd.Timestamp("2020-12-31").date())
    app.selectbox(key="v4_product").set_value("Kerosene-type jet fuel").run()
    app.selectbox(key="v4b_product").set_value("Kerosene-type jet fuel").run()
    app.selectbox(key="v4b_year").set_value("2022").run()
    app.selectbox(key="v4_year").set_value("2019").run()
    assert app.date_input(key="v4_dates").value == (pd.Timestamp("2019-01-01").date(), pd.Timestamp("2019-12-31").date())
    assert not app.exception


def test_reference_range_and_events() -> None:
    stocks = load("product_stocks", DATASETS["product_stocks"][0])
    week = stocks.loc[(stocks["series_id"] == "WDISTUS1") & (stocks["week_of_year"] == 39)]
    reference = week.loc[week["year"].between(2019, 2025), "stock_mbbl"]
    row = week.loc[week["year"] == 2026].iloc[0]
    assert abs(row["ref_mean_mbbl"] - reference.mean()) < 1e-6
    assert abs(row["deviation_pct"] - (row["stock_mbbl"] / reference.mean() - 1) * 100) < 1e-6
    events = an.event_table(load("crude_buffer", DATASETS["crude_buffer"][0])).set_index("Event window")
    assert events.loc["US-Iran conflict 2026", "SPR change"] < 0


def test_spearman() -> None:
    r, n = an.spearman(pd.Series([1, 2, 3, 4]), pd.Series([40, 30, 20, 10]))
    assert n == 4 and abs(r + 1) < 1e-12


def test_event_periods(monkeypatch) -> None:
    assert an.continuous(["COVID-19", "Russia-Ukraine war"])
    assert an.continuous(["Russia-Ukraine war", "US-Iran conflict 2026"])
    assert an.continuous(an.EVENT_LABELS)
    assert not an.continuous(["COVID-19", "US-Iran conflict 2026"])
    app = run_app(monkeypatch)
    pills = app.button_group(key="v1_events")
    pills.set_value(["COVID-19"]).run()
    assert app.date_input(key="v1_dates").value == (pd.Timestamp("2020-03-11").date(), pd.Timestamp("2023-05-05").date())
    app.button_group(key="v1_events").set_value(["COVID-19", "US-Iran conflict 2026"]).run()
    assert app.button_group(key="v1_events").value == ["COVID-19"]
    assert any("do not touch" in item.value for item in app.warning)
    assert not app.exception


def test_phases_add_up() -> None:
    buffer = load("crude_buffer", DATASETS["crude_buffer"][0])
    phases = an.phase_table(buffer)
    spr = buffer.loc[buffer["stock_type"] == "Strategic Petroleum Reserve"].set_index("date")["stock_mbbl"]
    total = spr.iloc[-1] - spr.iloc[0]
    assert abs(phases["SPR change"].sum() - total) < 0.5


def test_price_tables_cover_brent_and_wti() -> None:
    stocks = load("product_stocks", DATASETS["product_stocks"][0])
    part = stocks.loc[stocks["product"] == "Distillate fuel oil"]
    groups = an.deviation_groups(part)
    assert {"Mean Brent price ($ per barrel)", "Mean WTI price ($ per barrel)"} <= set(groups.columns)
    assert groups["Weeks"].sum() == len(part)
    periods = an.period_table(part)
    assert "Spearman correlation with WTI within the period" in periods.columns
    assert periods["Weeks"].sum() == len(part)


def test_week_groups_follow_the_clicked_events() -> None:
    dates = pd.Series(["2019-06-07", "2021-06-04", "2022-06-03", "2026-06-05"])
    default = an.week_groups(dates)
    assert default.tolist() == ["Before COVID-19", "COVID-19", "Russia-Ukraine war", "US-Iran conflict"]
    only_covid = an.week_groups(pd.Series(["2020-06-05", "2022-06-03"]), ["COVID-19"])
    assert only_covid.tolist() == ["COVID-19", "COVID-19"]
    both = an.week_groups(pd.Series(["2020-06-05", "2022-06-03"]), ["COVID-19", "Russia-Ukraine war"])
    assert both.tolist() == ["COVID-19", "Russia-Ukraine war"]
    assert an.events_under_way("2022-06-03") == ["COVID-19", "Russia-Ukraine war"]


def test_regional_barrel_chart_and_summary() -> None:
    from oil_src.views import barrel_chart

    regional = load("regional_stocks", DATASETS["regional_stocks"][0])
    part = regional.loc[(regional["product"] == "Distillate fuel oil") & (regional["year"] == 2026)]
    summary = an.regional_summary(part)
    gap = summary["Stock (million barrels)"] - part.sort_values("date").groupby("region").last()["ref_mean_mbbl"].round(1).values
    assert (summary["Difference from the 2019-2025 mean (million barrels)"] - gap).abs().max() < 0.11
    fig = barrel_chart(part, "Distillate fuel oil", "2026-01-01", "2026-09-25")
    stock_lines = [t for t in fig.data if t.name and t.name == "Stock"]
    assert len(stock_lines) == part["region"].nunique() == 5
    assert all(len(t.y) == len(part) // 5 for t in stock_lines)
    table = an.regional_barrel_table(part)
    assert len(table) == 5
    assert (table["Lowest stock (million barrels)"] <= table["Mean stock (million barrels)"]).all()
