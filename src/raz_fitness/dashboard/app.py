"""Raz Fitness Health Dashboard — main Streamlit app."""

import streamlit as st

st.set_page_config(
    page_title="Raz Fitness",
    page_icon="\U0001f4aa",
    layout="wide",
)

st.title("Raz Fitness Health Dashboard")
st.markdown(
    "Track your health data from Oura Ring, Garmin Connect, RepCount, and Function Health."
)

oura_page = st.Page("pages/1_oura.py", title="Oura Ring", icon="\U0001f4a4")
garmin_page = st.Page("pages/2_garmin.py", title="Garmin Runs", icon="\U0001f3c3")
repcount_page = st.Page("pages/3_repcount.py", title="RepCount", icon="\U0001f3cb")
fh_page = st.Page("pages/4_function_health.py", title="Function Health", icon="\U0001f9ea")

pg = st.navigation([oura_page, garmin_page, repcount_page, fh_page])
pg.run()
