import streamlit as st

from app import core
from pipeline import refresh

st.title("Data")
m = core.matches()
st.html(f'<p class="lede">{len(m):,} matches since {m.date.min()[:4]}, scraped from Wikipedia. Every row links to the page it came from.</p>')
c1, c2, c3, c4 = st.columns([2, 2, 2, 3])
names = sorted(set(m.home) | set(m.away))
one = c1.selectbox("Team", ["Any", *names])
two = c2.selectbox("Against", ["Any", *names])
kinds = c3.multiselect("Type of match", sorted(m.kind.unique()), placeholder="All")
first, last = int(m.date.min()[:4]), int(m.date.max()[:4])
years = c4.slider("Years", first, last, (first, last))
show = m[m.date.str[:4].astype(int).between(*years)]
for t in (one, two):
    if t != "Any":
        show = show[(show.home == t) | (show.away == t)]
if kinds:
    show = show[show.kind.isin(kinds)]
if show.empty:
    st.info("No matches fit these filters. Widen the years or remove a team.")
else:
    st.write(f"{len(show):,} matches")
    cols = {"date": "Date", "home": "Team 1", "home_score": "Goals 1", "away_score": "Goals 2", "away": "Team 2", "home_pens": "Pens 1", "away_pens": "Pens 2",
            "competition": "Competition", "stage": "Stage", "venue": "Venue", "score_status": "Score check", "pages": "Pages", "source_url": "Source"}
    view = show[list(cols)].rename(columns=cols)
    text = ["Competition", "Stage", "Venue"]
    view[text] = view[text].fillna("")
    view[["Pens 1", "Pens 2"]] = view[["Pens 1", "Pens 2"]].astype("string").replace(r"\.0$", "", regex=True).fillna("")
    st.dataframe(view.head(2000), hide_index=True, width="stretch", height=460, column_config={
        "Source": st.column_config.LinkColumn(display_text="Open page"), "Pages": st.column_config.NumberColumn(help="How many pages list this match")})
    if len(view) > 2000:
        st.caption("Showing the newest 2,000. The download has all of them.")
    st.download_button("Download these matches (CSV)", view.to_csv(index=False).encode("utf-8-sig"), "matches.csv", "text/csv", icon=":material/download:")

st.subheader("Refresh the data")


@st.fragment(run_every=3 if refresh.read_status(core.ROOT)["state"] == "running" else None)
def panel() -> None:
    s = refresh.read_status(core.ROOT)
    running = s["state"] == "running"
    if running:
        st.session_state.watching = True
        st.progress(min(s["step"] / len(s["steps"]), 1.0), text=f"Step {min(s['step'] + 1, len(s['steps']))} of {len(s['steps'])}: {s['steps'][min(s['step'], len(s['steps']) - 1)]}")
        st.caption(s["message"])
    elif st.session_state.pop("watching", False):
        st.rerun()
    elif s["state"] == "done":
        st.success(f"Last refresh finished {s['finished'][:16].replace('T', ' ')} UTC. {s['message']}")
    elif s["state"] == "failed":
        st.error(s["message"])
    if not running and st.button("Fetch new results", type="primary", icon=":material/sync:"):
        refresh.start(core.ROOT)
        st.session_state.watching = True
        import time
        for _ in range(40):
            time.sleep(0.25)
            if refresh.read_status(core.ROOT)["state"] == "running":
                st.rerun()
        st.session_state.pop("watching")
        st.warning("The refresh did not start. Another scrape may be running already, so try again in a few minutes.")
    log = core.ROOT / "logs/refresh.log"
    if log.exists():
        with st.expander("Log"):
            st.code("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]), language=None)


if core.PUBLIC:
    st.write(f"This online copy has results up to {m.date.max()}. New results are added when its owner updates it.")
else:
    st.write("This runs in the background, and you can keep using the app. It asks Wikipedia for at most one page a second, so it takes a while. Pages saved in the last 12 hours are not downloaded again. New files replace the old ones only if every check passes.")
    panel()
with st.expander("How good is the data?"):
    st.markdown((core.ROOT / "reports/data_quality.md").read_text(encoding="utf-8"))
st.caption("Text from Wikipedia is available under CC BY-SA 4.0. Flags: flag-icons (MIT). Font: Archivo (OFL). 3D: three.js (MIT).")
