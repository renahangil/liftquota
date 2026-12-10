from base64 import b64encode
import json
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from app_text import AppText, LANGUAGES
from benchmark_data import ARMS, POLICIES, QUOTAS, load_benchmark, release_data, release_manifest


BRAND = Path(__file__).resolve().parent / "assets" / "brand"


def database_dsn():
    try:
        return st.secrets.get("LIFTQUOTA_DATABASE_URL")
    except StreamlitSecretNotFoundError:
        return None


@st.cache_data(ttl=30, show_spinner=False)
def benchmark_records(_dsn):
    return load_benchmark(_dsn)


def header(language):
    logo = b64encode((BRAND / "LiftQuota-horizontal-dark.svg").read_bytes()).decode("ascii")
    st.html(f"""
        <style>
        .liftquota-brand {{ margin: 0; padding: .5rem .75rem;
            background: #16131b; border-radius: .5rem; }}
        .liftquota-brand img {{ display: block; width: 220px; max-width: 100%; height: auto; }}
        .st-key-language [data-testid="stSelectbox"] [role="group"] {{
            min-height: 34px; border-radius: .55rem;
        }}
        .st-key-language input[role="combobox"] {{ padding-block: .35rem; font-size: .875rem; }}
        .st-key-language [data-testid="stSelectbox"] [role="group"]:focus-within {{
            outline: 2px solid currentColor; outline-offset: 2px;
        }}
        </style>
        <h1 class="liftquota-brand" lang="{language}">
            <img src="data:image/svg+xml;base64,{logo}" alt="LiftQuota">
        </h1>
    """)


def format_visits(row, t):
    visits = t.number(row["visits"])
    rows = t.number(row["rows"])
    rate = t.number(row["visits"] / row["rows"], ".2%")
    return f"{visits} / {rows} ({rate})"


def benchmark(t):
    st.header(t("holdout"))
    st.caption(t("fold"))
    st.caption(t("quota_help"))
    quota = st.select_slider(
        t("quota"), QUOTAS, value=10, format_func=lambda q: f"{q}%", key="benchmark_quota",
        help=t("quota_help"),
    )
    try:
        records, source = benchmark_records(database_dsn())
    except (OSError, ValueError, KeyError):
        st.warning(t("unavailable"))
        return

    selected = {
        (row["policy"], row["arm"]): row
        for row in records
        if row["quota"] == quota and row["kind"] == "selected"
    }
    eligible = sum(row["rows"] for row in records if row["kind"] == "eligible")
    selected_count = sum(selected["random", arm]["rows"] for arm in ARMS)
    st.metric(t("selected"), t.number(selected_count))
    st.caption(t("selected_help", selected=t.number(selected_count), eligible=t.number(eligible)))
    if source == "fallback":
        st.warning(t(source))
    else:
        st.caption(t(source))

    st.subheader(t("rate"))
    st.caption(t("rate_help"))
    figure = go.Figure()
    for arm, color in zip(ARMS, ("#175A68", "#AA4B24")):
        counts = [selected[policy, arm] for policy in POLICIES]
        figure.add_bar(
            name=t(arm),
            x=[t(policy) for policy in POLICIES],
            y=[row["visits"] / row["rows"] for row in counts],
            customdata=[format_visits(row, t) for row in counts],
            marker_color=color,
            hovertemplate="%{x}<br>%{customdata}<extra>%{fullData.name}</extra>",
        )
    figure.update_layout(
        barmode="group", yaxis_tickformat=".0%", xaxis_title=None,
        legend=dict(orientation="h", y=1.1), height=340,
        separators=".," if t.language == "en" else ",.",
    )
    st.plotly_chart(figure, config={"displayModeBar": False})
    st.table([
        {t("policy"): t(policy), **{t(arm): format_visits(selected[policy, arm], t) for arm in ARMS}}
        for policy in POLICIES
    ])

    st.subheader(t("overlap"))
    st.caption(t("overlap_help"))
    overlaps = {
        (row["policy"], row["other_policy"]): row["rows"]
        for row in records if row["quota"] == quota and row["kind"] == "overlap"
    }
    st.table([
        {
            t("pair"): f"{t(policy)} / {t(other)}",
            t("shared"): t.number(overlaps[policy, other]),
            t("share"): t.number(overlaps[policy, other] / selected_count, ".2%"),
        }
        for policy, other in (("random", "propensity"), ("random", "uplift"), ("propensity", "uplift"))
    ])
    st.caption(t("causality"))
    st.markdown(t(
        "attribution",
        dataset="[Criteo Uplift Modeling Dataset v2.1](https://ailab.criteo.com/criteo-uplift-prediction-dataset/)",
        license="[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)",
    ))


def synthetic(t):
    st.header(t("synthetic"))
    st.caption(t("scenario_intro"))
    try:
        defaults = json.loads(release_data("synthetic.json", release_manifest()))
    except (OSError, ValueError, KeyError):
        st.warning(t("scenario_unavailable"))
        return

    inputs, assumptions = st.columns(2)
    inputs.subheader(t("contact_inputs"))
    eligible = inputs.number_input(
        t("eligible"), min_value=0, value=defaults["eligible"], key="scenario_eligible",
    )
    quota = inputs.slider(t("scenario_quota"), 0, 100, defaults["quota"], key="scenario_quota")
    cost = inputs.number_input(
        t("cost"), min_value=0.0, value=defaults["cost"], key="scenario_cost",
    )
    assumptions.subheader(t("value_inputs"))
    visits = assumptions.number_input(
        t("incremental"), min_value=0.0, max_value=100.0,
        value=defaults["incremental_rate_percent"], key="scenario_rate", help=t("incremental_help"),
    )
    visit_value = assumptions.number_input(
        t("visit_value"), min_value=0.0, value=defaults["visit_value"], key="scenario_visit_value",
    )
    contacts = eligible * quota // 100
    total_cost = contacts * cost
    total_value = contacts * (visits / 100) * visit_value
    st.subheader(t("results"))
    contact_metric, cost_metric, roi_metric = st.columns(3)
    contact_metric.metric(t("contacts"), t.number(contacts))
    cost_metric.metric(t("total_cost"), t.currency(total_cost))
    roi_metric.metric(t("roi"), t.number((total_value - total_cost) / total_cost, ".1%")
                      if total_cost > 0 else t("undefined"))
    st.caption(t("roi_help"))


def remember_view(widget_key):
    st.session_state["selected_view"] = st.session_state[widget_key]


st.set_page_config(page_title="LiftQuota", page_icon=str(BRAND / "favicon-32.png"), layout="wide")
header(st.session_state.get("language", "en"))
language = st.selectbox(
    AppText(st.session_state.get("language", "en"))("language"),
    options=LANGUAGES, format_func=LANGUAGES.__getitem__, key="language", width=184,
)
t = AppText(language)
st.write(t("intro"))
views = ("benchmark", "synthetic")
view_key = f"view_{language}"
page = st.radio(
    t("view"), views, index=views.index(st.session_state.get("selected_view", "benchmark")),
    format_func=t, horizontal=True, key=view_key, on_change=remember_view, args=(view_key,),
)
if page == "benchmark":
    benchmark(t)
else:
    synthetic(t)
