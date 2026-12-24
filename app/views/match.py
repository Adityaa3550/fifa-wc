import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from app import core, ui

names = sorted(core.ratings()["team"])
st.title("Match predictor")
q = st.query_params
pick = lambda key, other: names.index(q[key]) if q.get(key) in names else names.index(other)
c1, c2, c3, c4 = st.columns([3, 3, 3, 3])
a = c1.selectbox("First team", names, index=pick("a", "Spain"))
b = c2.selectbox("Second team", names, index=pick("b", "Argentina"))
venue = c3.selectbox("Played in", ["neutral", "home", "away"], format_func=lambda v: {"neutral": "A neutral country", "home": a, "away": b}[v])
kind = c4.selectbox("Type of match", list(core.KINDS))
if a == b:
    st.info("Pick two different teams.")
    st.stop()
r = core.predict(a, b, venue, core.KINDS[kind])
p, goals = r["p"], r["goals"]
ui.stage([(a, p[0], f"{p[0]:.0%} to win"), (b, p[2], f"{p[2]:.0%} to win")], mode="duel", key="duel")
ui.split(a, b, p)
st.caption(f"After 90 minutes. Expected goals: {a} {goals[0]:.1f}, {b} {goals[1]:.1f}. Uses results up to {core.live()[1].today}.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Likely scores")
    g = r["grid"][:6, :6]
    i, j = np.unravel_index(np.argmax(r["grid"]), r["grid"].shape)
    st.write(f"The likeliest single score is **{a} {i}–{j} {b}** ({r['grid'][i, j]:.0%}). Most exact scores are long shots.")
    cells = '<div class="h"></div>' + "".join(f'<div class="h">{y}</div>' for y in range(6))
    for x in range(6):
        cells += f'<div class="h" style="display:grid;place-items:center">{x}</div>' + "".join(
            f'<div style="background:color-mix(in srgb, var(--accent) {100 * g[x, y] / g.max() * .75:.0f}%, var(--panel))" title="{ui.esc(a)} {x}–{y} {ui.esc(b)}: {g[x, y]:.1%}">{100 * g[x, y]:.0f}%</div>' for y in range(6))
    st.html(f'<div class="note" style="margin-bottom:6px">{ui.esc(a)} goals down the side, {ui.esc(b)} goals across the top</div>'
            f'<div class="grid9" style="grid-template-columns:24px repeat(6,1fr)">{cells}</div>')
with right:
    st.subheader("What moved the forecast")
    parts = r["parts"].sort_values(key=abs, ascending=False)
    k = ui.colors()
    df = pd.DataFrame({"part": parts.index, "value": parts.to_numpy(), "towards": np.where(parts > 0, a, b)})
    base = alt.Chart(df).encode(y=alt.Y("part:N", sort=None, title=None, axis=alt.Axis(labelLimit=230, grid=False)),
                                tooltip=[alt.Tooltip("part", title="Input"), alt.Tooltip("towards", title="Towards"), alt.Tooltip("value", format="+.2f", title="SHAP value")])
    ui.chart(base.mark_bar(size=16, cornerRadiusEnd=4).encode(
        x=alt.X("value:Q", title=f"← towards {b}  |  towards {a} →", axis=alt.Axis(tickCount=5)),
        color=alt.Color("towards:N", scale=alt.Scale(domain=[a, b], range=[k["accent"], k["ink"]]))), 300)
    st.caption("SHAP values split the forecast between its inputs, in log-odds. They show what the model used. They do not show what causes a team to win.")

t = core.matches()
past = t[((t.home == a) & (t.away == b)) | ((t.home == b) & (t.away == a))]
past = past[past.home_score.notna()]
st.subheader(f"They have met {len(past)} times" if len(past) else "They have never met in the database")
if len(past):
    won = lambda x: int((((past.home == x) & (past.home_score > past.away_score)) | ((past.away == x) & (past.away_score > past.home_score))).sum())
    st.write(f"{a} won {won(a)}, {b} won {won(b)}, and {int((past.home_score == past.away_score).sum())} were level.")
    ui.table(["Match", "Score", "Date", "Competition"],
             [[f"{ui.flag(m['home'], 24)} {ui.esc(m['home'])} v {ui.esc(m['away'])} {ui.flag(m['away'], 24)}", ui.score(m), m["date"], ui.esc(m["competition"] or m["kind"])] for _, m in past.head(8).iterrows()], left=(0, 3))
with st.expander("What the other models say"):
    ui.table(["Model", f"{a} win", "Draw", f"{b} win"], [[n, *map(ui.pct, v)] for n, v in {core.live()[0]["chosen"] + " (used above)": p, **r["others"]}.items()])
