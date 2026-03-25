"""Raz Fitness Health Dashboard — Streamlit Cloud entry point."""

from pathlib import Path

import streamlit as st

from raz_fitness.dashboard.boot import ensure_db

st.set_page_config(
    page_title="Raz Fitness",
    page_icon="\U0001f4aa",
    layout="wide",
)

# Ensure database exists and is seeded on first run
ensure_db()

st.title("Raz Fitness Health Dashboard")
st.markdown(
    "Track your health data from Oura Ring, Garmin Connect, RepCount, and Function Health."
)

pages_dir = Path(__file__).resolve().parent / "src" / "raz_fitness" / "dashboard" / "pages"
oura_page = st.Page(str(pages_dir / "1_oura.py"), title="Oura Ring", icon="\U0001f4a4")
garmin_page = st.Page(str(pages_dir / "2_garmin.py"), title="Garmin Runs", icon="\U0001f3c3")
repcount_page = st.Page(str(pages_dir / "3_repcount.py"), title="RepCount", icon="\U0001f3cb")
fh_page = st.Page(
    str(pages_dir / "4_function_health.py"), title="Function Health", icon="\U0001f9ea"
)

pg = st.navigation([oura_page, garmin_page, repcount_page, fh_page])
pg.run()
