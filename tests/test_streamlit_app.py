from pathlib import Path
import shutil

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import benchmark_data
from app_text import AppText, LANGUAGES, MESSAGES


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "quota,count,random_control,propensity_treated,uplift_overlap",
    [
        (5, "139,775", "750 / 20,925 (3.58%)", "60,104 / 120,905 (49.71%)", "68,876"),
        (10, "279,551", "1,515 / 41,983 (3.61%)", "87,030 / 240,701 (36.16%)", "171,791"),
        (20, "559,103", "3,089 / 83,873 (3.68%)", "104,904 / 478,475 (21.92%)", "380,225"),
    ],
)
def test_holdout_matches_phase_5_report(quota, count, random_control, propensity_treated, uplift_overlap):
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    app.select_slider[0].set_value(quota).run(timeout=30)

    assert not app.exception
    assert app.metric[0].label == "Selected rows"
    assert app.metric[0].value == count
    assert any("2,795,517 eligible holdout rows" in caption.value for caption in app.caption)
    assert app.table[0].value.iloc[0]["Control"] == random_control
    assert app.table[0].value.iloc[1]["Treatment"] == propensity_treated
    assert app.table[1].value.iloc[2]["Shared rows"] == uplift_overlap


def test_synthetic_navigation_and_zero_budget():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    app.radio[0].set_value("synthetic").run(timeout=30)
    assert [m.value for m in app.metric] == ["1,000", "$500.00", "50.0%"]

    app.slider[0].set_value(0).run(timeout=30)
    assert [m.value for m in app.metric] == ["0", "$0.00", "Undefined"]

    app.slider[0].set_value(100).run(timeout=30)
    assert [m.value for m in app.metric] == ["10,000", "$5,000.00", "50.0%"]

    app.number_input[1].set_value(0.0).run(timeout=30)
    assert [m.value for m in app.metric] == ["10,000", "$0.00", "Undefined"]
    app.radio[0].set_value("benchmark").run(timeout=30)
    assert not app.exception
    assert app.metric[0].label == "Selected rows"


@pytest.mark.parametrize("corrupt", [False, True])
def test_benchmark_resource_unavailable(tmp_path, monkeypatch, corrupt):
    release = tmp_path / "release"
    release.mkdir()
    for name in ("manifest.json", "synthetic.json"):
        shutil.copyfile(ROOT / "release" / name, release / name)
    if corrupt:
        (release / "criteo-holdout.parquet").write_bytes(b"corrupt")
    monkeypatch.setattr(benchmark_data, "RELEASE", release)
    st.cache_data.clear()

    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    assert not app.exception
    assert "Benchmark results are unavailable" in app.warning[0].value
    app.radio[0].set_value("synthetic").run(timeout=30)
    assert not app.exception
    assert app.metric[0].value == "1,000"


def test_language_preserves_current_view_and_values():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    assert app.selectbox(key="language").value == "en"
    app.select_slider(key="benchmark_quota").set_value(20).run()
    app.selectbox(key="language").set_value("pt").run()
    assert not app.exception
    assert app.select_slider(key="benchmark_quota").value == 20
    assert app.metric[0].label == "Linhas selecionadas"
    assert app.metric[0].value == "559.103"
    assert app.table[0].value.iloc[0]["Controle"] == "3.089 / 83.873 (3,68%)"

    app.radio(key="view_pt").set_value("synthetic").run()
    app.slider(key="scenario_quota").set_value(20).run()
    app.number_input(key="scenario_cost").set_value(0.25).run()
    app.selectbox(key="language").set_value("es").run()
    assert not app.exception
    assert app.radio(key="view_es").value == "synthetic"
    assert app.header[0].value == "Escenario sintético"
    assert [metric.value for metric in app.metric] == ["2.000", "US$ 500,00", "200,0%"]
    app.selectbox(key="language").set_value("en").run()
    assert [metric.value for metric in app.metric] == ["2,000", "$500.00", "200.0%"]


def test_every_message_is_available_in_every_language():
    assert all(len(translations) == len(LANGUAGES) and all(translations)
               for translations in MESSAGES.values())
    assert AppText("pt")("selected_help", selected="1", eligible="2").startswith("Cada política")
