import altair as alt
import pandas as pd
import streamlit as st

from app import core, ui

table = core.ratings()
names = sorted(table["team"])
asked = st.query_params.get("team")
name = st.selectbox("Team", names, index=names.index(asked if asked in names else "Spain"))
row = table[table.team == name].iloc[0]
st.html(f'<div class="big">{ui.flag(name, 190)}<div><h1>{ui.esc(name)}</h1><p>Number {row["rank"]} in the world by Elo rating, {ui.esc(row["confederation"] or "no confederation")}</p></div></div>')

m = core.matches()
m = m[((m.home == name) | (m.away == name)) & m.home_score.notna()].copy()
home = m.home == name
m["for"], m["against"] = m.home_score.where(home, m.away_score), m.away_score.where(home, m.home_score)
m["other"] = m.away.where(home, m.home)
m["r"] = ["W" if f > a else "L" if f < a else "D" for f, a in zip(m["for"], m["against"])]
history = core.elo_history()
history = history[history.team == name]
peak = history.loc[history.elo.idxmax()]
ui.tiles([("Elo rating now", f"{row.elo:.0f}"), (f"highest rating, {peak.date:%B %Y}", f"{peak.elo:.0f}"), ("matches in the database", f"{len(m):,}"),
          ("won", f"{(m.r == 'W').mean():.0%}"), ("goals per match", f"{m['for'].mean():.1f}")])
st.subheader("Last ten matches")
last = m.head(10)[::-1]
st.html('<div class="form" aria-hidden="true">' + "".join(f'<span class="{x["r"]}" title="{x["date"]} {ui.esc(x["other"])}">{x["r"]}</span>' for _, x in last.iterrows()) + "</div>")
ui.table(["Opponent", "Result", "Score", "Date", "Competition"],
         [[ui.team(x["other"]), {"W": "Won", "D": "Drew", "L": "Lost"}[x["r"]], f"{int(x['for'])}–{int(x['against'])}", x["date"], ui.esc(x["competition"] or x["kind"])] for _, x in m.head(10).iterrows()], left=(0, 4))

st.subheader("Elo rating over time")
rival = st.selectbox("Compare with", ["No one", *[n for n in names if n != name]])
data = history if rival == "No one" else pd.concat([history, core.elo_history().query("team == @rival")])
k = ui.colors()
data = data.assign(month=data.date.dt.to_period("Q").dt.start_time).groupby(["team", "month"], as_index=False).last()
order = [name] + ([rival] if rival != "No one" else [])
near = alt.selection_point(nearest=True, on="pointermove", fields=["month"], empty=False, clear="pointerout")
base = alt.Chart(data).encode(x=alt.X("month:T", title=None, axis=alt.Axis(grid=False, tickCount=8)), y=alt.Y("elo:Q", title="Elo rating", scale=alt.Scale(zero=False), axis=alt.Axis(tickCount=5, format="d")),
                              color=alt.Color("team:N", scale=alt.Scale(domain=order, range=[k["accent"], k["ink"]]), legend=alt.Legend() if len(order) > 1 else None))
dots = base.mark_circle(size=80, stroke=k["bg"], strokeWidth=2).encode(opacity=alt.condition(near, alt.value(1), alt.value(0)),
    tooltip=[alt.Tooltip("team", title="Team"), alt.Tooltip("month:T", title="Quarter from", format="%b %Y"), alt.Tooltip("elo", title="Elo", format=".0f")]).add_params(near)
ui.chart(base.mark_line(strokeWidth=2) + dots, 320)
st.caption("The rating goes up after a better result than expected and down after a worse one. It is this project’s own rating, not FIFA’s.")

left, right = st.columns(2, gap="large")
cups = m[m.competition_class == "world_cup"]
with left:
    st.subheader("World Cup record")
    if cups.empty:
        st.write("No World Cup matches in the database.")
    else:
        g = cups.groupby("competition").agg(date=("date", "min"), p=("r", "size"), w=("r", lambda r: (r == "W").sum()), d=("r", lambda r: (r == "D").sum()), l=("r", lambda r: (r == "L").sum()), f=("for", "sum"), a=("against", "sum")).sort_values("date", ascending=False)
        ui.table(["Year", "Played", "Won", "Drew", "Lost", "Goals"], [[c.split()[0], str(x.p), str(x.w), str(x.d), str(x.l), f"{int(x.f)}–{int(x.a)}"] for c, x in g.iterrows()])
        st.caption("Shoot-outs count as draws.")
with right:
    st.subheader("Most frequent opponents")
    g = m.groupby("other").agg(p=("r", "size"), w=("r", lambda r: (r == "W").sum()), d=("r", lambda r: (r == "D").sum()), l=("r", lambda r: (r == "L").sum())).sort_values("p", ascending=False).head(8)
    ui.table(["Opponent", "Played", "Won", "Drew", "Lost"], [[ui.team(o), str(x.p), str(x.w), str(x.d), str(x.l)] for o, x in g.iterrows()])
squad = core.sql("""SELECT p.name AS Player, position AS Position, round(age, 1) AS Age, caps AS Caps, goals AS Goals, club AS Club, source_url AS Source
    FROM squads JOIN players p USING (player_id) JOIN teams t USING (team_id) WHERE t.name = ? AND competition = '2026 FIFA World Cup' ORDER BY shirt_number""", (name,))
if len(squad):
    with st.expander(f"2026 World Cup squad ({len(squad)} players)"):
        st.dataframe(squad, hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="Open page")})
