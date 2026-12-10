from pathlib import Path
import shutil

import pytest
from streamlit.testing.v1 import AppTest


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
    assert app.title[0].value == "LiftQuota"
    assert app.metric[0].label == "Selected rows"
    assert app.metric[0].value == count
    assert "2,795,517 eligible holdout rows" in app.caption[1].value
    assert app.table[0].value.iloc[0]["Control"] == random_control
    assert app.table[0].value.iloc[1]["Treatment"] == propensity_treated
    assert app.table[1].value.iloc[2]["Shared rows"] == uplift_overlap


def test_synthetic_navigation_and_zero_budget():
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run(timeout=30)
    app.radio[0].set_value("Synthetic scenario").run(timeout=30)
    assert [m.value for m in app.metric] == ["1,000", "$500.00", "50.0%"]

    app.slider[0].set_value(0).run(timeout=30)
    assert [m.value for m in app.metric] == ["0", "$0.00", "Undefined"]

    app.slider[0].set_value(100).run(timeout=30)
    assert [m.value for m in app.metric] == ["10,000", "$5,000.00", "50.0%"]

    app.number_input[1].set_value(0.0).run(timeout=30)
    assert [m.value for m in app.metric] == ["10,000", "$0.00", "Undefined"]
    app.radio[0].set_value("Benchmark").run(timeout=30)
    assert not app.exception
    assert app.metric[0].label == "Selected rows"


@pytest.mark.parametrize("corrupt", [False, True])
def test_benchmark_resource_unavailable(tmp_path, corrupt):
    app_path = tmp_path / "streamlit_app.py"
    shutil.copyfile(ROOT / app_path.name, app_path)
    shutil.copytree(ROOT / "assets", tmp_path / "assets")
    release = tmp_path / "release"
    release.mkdir()
    for name in ("manifest.json", "synthetic.json"):
        shutil.copyfile(ROOT / "release" / name, release / name)
    if corrupt:
        (release / "criteo-holdout.parquet").write_bytes(b"corrupt")

    app = AppTest.from_file(str(app_path)).run(timeout=30)
    assert not app.exception
    assert "Benchmark results are unavailable" in app.warning[0].value
    app.radio[0].set_value("Synthetic scenario").run(timeout=30)
    assert not app.exception
    assert app.metric[0].value == "1,000"
