"""Run with `wc app`, or `streamlit run app/main.py` from the project folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import streamlit as st

from app import core, ui

st.set_page_config(page_title="World Cup forecast", page_icon="⚽", layout="wide")
ui.style()
missing = [str(p.relative_to(core.ROOT)) for p in (core.DB, core.FEATURES, core.SAVED / "live.joblib", core.SAVED / "frozen.joblib",
           core.ROOT / "forecasts" / core.NAME, core.ROOT / "reports/report_card_2026.json") if not p.exists()]
if missing:
    st.title("The data is not ready yet")
    st.error("These files are missing: " + ", ".join(missing) + ". Run the commands in README.md in order, then reload this page.")
    st.stop()
page = st.navigation([
    st.Page("views/home.py", title="Home", icon=":material/stadium:", default=True),
    st.Page("views/match.py", title="Match predictor", icon=":material/sports_soccer:"),
    st.Page("views/simulator.py", title="Simulator", icon=":material/account_tree:"),
    st.Page("views/team.py", title="Teams", icon=":material/flag:"),
    st.Page("views/report.py", title="2026 report card", icon=":material/fact_check:"),
    st.Page("views/lab.py", title="Model lab", icon=":material/science:"),
    st.Page("views/data.py", title="Data", icon=":material/database:"),
], position="top")
try:
    page.run()
except Exception as exc:                 # keep the rest of the app usable and say what happened
    st.error(f"This page could not be shown ({type(exc).__name__}: {exc}). The other pages still work. If a data refresh is running, try again in a minute.")
    with st.expander("Details"):
        st.exception(exc)
