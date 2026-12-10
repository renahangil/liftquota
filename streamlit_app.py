from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import plotly.graph_objects as go
import pyarrow.parquet as pq
import streamlit as st


ROOT = Path(__file__).resolve().parent
BRAND = ROOT / "assets" / "brand"
RELEASE = ROOT / "release"
POLICIES = {
    "random": "Random selection",
    "propensity": "Visit propensity",
    "uplift": "Estimated uplift",
}
ARMS = {"control": "Control", "treated": "Treatment"}
QUOTAS = (5, 10, 20)


def release_data(filename):
    manifest = json.loads((RELEASE / "manifest.json").read_text(encoding="utf-8"))
    payload = (RELEASE / filename).read_bytes()
    if sha256(payload).hexdigest() != manifest["files"][filename]["sha256"]:
        raise ValueError("Release file checksum mismatch")
    return payload


def benchmark():
    st.header("Criteo v2.1 holdout")
    st.caption("Offline evaluation · fold 5 · observed visits")
    quota = st.select_slider("Reach quota", QUOTAS, value=10, format_func=lambda q: f"{q}%")
    try:
        table = pq.read_table(BytesIO(release_data("criteo-holdout.parquet")))
    except (OSError, ValueError, KeyError):
        st.warning("Benchmark results are unavailable. The synthetic scenario is still available.")
        return

    records = table.to_pylist()
    selected = {
        (row["policy"], row["arm"]): row
        for row in records
        if row["quota"] == quota and row["kind"] == "selected"
    }
    eligible = sum(row["rows"] for row in records if row["kind"] == "eligible")
    selected_count = sum(selected["random", arm]["rows"] for arm in ARMS)
    st.metric("Selected rows", f"{selected_count:,}", help="Selected rows per policy.")
    st.caption(f"Each policy selects {selected_count:,} of {eligible:,} eligible holdout rows.")

    st.subheader("Observed visit rate by assignment arm")
    figure = go.Figure()
    for (arm, label), color in zip(ARMS.items(), ("#175A68", "#AA4B24")):
        counts = [selected[policy, arm] for policy in POLICIES]
        figure.add_bar(
            name=label,
            x=list(POLICIES.values()),
            y=[row["visits"] / row["rows"] for row in counts],
            customdata=[(row["visits"], row["rows"]) for row in counts],
            marker_color=color,
            hovertemplate="%{x}<br>%{y:.2%} (%{customdata[0]:,} / %{customdata[1]:,})",
        )
    figure.update_layout(barmode="group", yaxis_tickformat=".0%", xaxis_title=None,
                         legend=dict(orientation="h", y=1.1), height=340)
    st.plotly_chart(figure)
    st.table([
        {
            "Policy": label,
            **{
                arm_label: visit_frequency(selected[policy, arm])
                for arm, arm_label in ARMS.items()
            },
        }
        for policy, label in POLICIES.items()
    ])

    st.subheader("Overlap at this quota")
    st.table([
        {
            "Policy pair": f"{POLICIES[row['policy']]} / {POLICIES[row['other_policy']]}",
            "Shared rows": f"{row['rows']:,}",
            "Share of each list": f"{row['rows'] / selected_count:.2%}",
        }
        for row in records
        if row["quota"] == quota and row["kind"] == "overlap"
    ])
    st.caption(
        "Rates describe observed visits within each assignment arm. Causal policy value "
        "remains inconclusive because the benchmark was subsampled and lacks assignment "
        "and inclusion probabilities by experiment."
    )
    st.markdown(
        "Noncommercial research demo. Aggregated from the corrected "
        "[Criteo Uplift Modeling Dataset v2.1](https://ailab.criteo.com/criteo-uplift-prediction-dataset/) "
        "by Criteo AI Lab (Diemert, Betlei, Renaudin and Amini, 2018). "
        "[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)."
    )


def visit_frequency(row):
    return f"{row['visits']:,} / {row['rows']:,} ({row['visits'] / row['rows']:.2%})"


def synthetic():
    st.header("Synthetic scenario")
    st.caption("Hypothetical inputs independent of the Criteo evaluation. Currency is in USD.")
    try:
        defaults = json.loads(release_data("synthetic.json"))
    except (OSError, ValueError, KeyError):
        st.warning("Synthetic scenario defaults are unavailable.")
        return

    inputs, assumptions = st.columns(2)
    eligible = inputs.number_input("Eligible contacts", min_value=0, value=defaults["eligible"])
    quota = inputs.slider("Scenario reach quota (%)", 0, 100, defaults["quota"])
    cost = inputs.number_input("Cost per contact (USD)", min_value=0.0, value=defaults["cost"])
    contacts = eligible * quota // 100
    visits = assumptions.number_input(
        "Hypothetical incremental visit rate (%)", min_value=0.0, max_value=100.0,
        value=defaults["incremental_rate_percent"],
    )
    visit_value = assumptions.number_input(
        "Value per incremental visit (USD)", min_value=0.0, value=defaults["visit_value"],
    )
    total_cost = contacts * cost
    total_value = contacts * (visits / 100) * visit_value
    contact_metric, cost_metric, roi_metric = st.columns(3)
    contact_metric.metric("Contacts", f"{contacts:,}")
    cost_metric.metric("Total cost", f"${total_cost:,.2f}")
    roi_metric.metric("Hypothetical ROI", f"{(total_value - total_cost) / total_cost:.1%}"
                      if total_cost > 0 else "Undefined")
    if total_cost == 0:
        st.caption("ROI is undefined when total cost is zero.")


st.set_page_config(page_title="LiftQuota", page_icon=str(BRAND / "favicon-32.png"), layout="wide")
st.image((BRAND / "LiftQuota-horizontal-light.svg").read_text(encoding="utf-8"), width=170)
st.title("LiftQuota")
st.write("Compare three targeting policies at the same reach quota.")

page = st.radio("View", ("Benchmark", "Synthetic scenario"), horizontal=True)
if page == "Benchmark":
    benchmark()
else:
    synthetic()
