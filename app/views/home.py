import streamlit as st

from app import core, ui

f, card = core.frozen(), core.report_card()
champion, scores = card["champion"], card["scores"][card["model"]]
place = "the favourite" if champion["rank"] == 1 else f"number {champion['rank']}"
st.title(f"{champion['team']} won the 2026 World Cup. The forecast had them as {place}.")
st.html('<p class="lede">Each team’s chance of the title, worked out after the tournament but only from matches up to 10 June 2026. Taller column, better chance. Drag to look around.</p>')
ui.stage([(t["team"], t["Champion"], f"{t['Champion']:.1%}") for t in f["teams"][:7]], key="home")
rounds = card["rounds"]
ui.tiles([("of 104 results after 90 minutes picked correctly", f"{scores['accuracy']:.0%}"),
          ("of the last 16 named in advance", f"{rounds['Round of 16']['forecast_top_teams_right']} of 16"),
          ("semi-finalists named in advance", f"{rounds['Semi-finals']['forecast_top_teams_right']} of 4"),
          ("matches in the database", f"{len(core.matches()):,}")])
st.html('<p class="note">The forecast was made in December 2026, after the tournament, by a model that saw no match after 10 June. '
        'One tournament is a small test, so read the report card before trusting it.</p>')
st.subheader("Where to go next")
links = [("views/match.py", "Match predictor", "Pick any two teams and a venue.", ":material/sports_soccer:"),
         ("views/simulator.py", "Simulator", "Fix results, pick winners, replay the bracket.", ":material/account_tree:"),
         ("views/report.py", "2026 report card", "What the forecast got right and wrong.", ":material/fact_check:")]
for col, (page, title, text, icon) in zip(st.columns(3), links):
    with col.container(border=True):
        st.page_link(page, label=f"**{title}**", icon=icon)
        st.write(text)
top = core.ratings().head(10)
st.subheader("Strongest teams right now")
ui.table(["Team", "Rank", "Elo rating", "Confederation"],
         [[ui.team(r.team), str(r.rank), f"{r.elo:.0f}", r.confederation] for r in top.itertuples()])
st.caption(f"Ratings include matches up to {core.live()[1].today}.")
