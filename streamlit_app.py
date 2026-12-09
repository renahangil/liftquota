from pathlib import Path

import streamlit as st


BRAND_DIR = Path(__file__).resolve().parent / "assets" / "brand"

st.set_page_config(
    page_title="LiftQuota",
    page_icon=str(BRAND_DIR / "favicon-32.png"),
)

st.image(
    (BRAND_DIR / "readme-banner.svg").read_text(encoding="utf-8"),
)
st.title("LiftQuota")
st.write("Who should your campaign reach?")
st.info(
    "The targeting comparison is in development. LiftQuota will compare "
    "random selection, propensity scoring, and uplift modeling at the same "
    "audience reach."
)

st.subheader("Interface preview")
st.image(
    (BRAND_DIR / "streamlit-preview.svg").read_text(encoding="utf-8"),
    caption="Design preview with illustrative data.",
)
