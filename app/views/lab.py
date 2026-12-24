import altair as alt
import pandas as pd
import streamlit as st

from app import core, ui

r, k = core.results(), ui.colors()
main = r["chosen"]
st.title("Model lab")
st.html(f'<p class="lede">Six models forecast the same {r["scores"][main]["matches"]:,} matches from 2020 to 10 June 2026. Each forecast came from a model trained only on earlier matches.</p>')
order = sorted(r["scores"], key=lambda n: r["scores"][n]["log_loss"])
ui.table(["Model", "Log loss", "Brier score", "Correct", "Calibration error", "Against Elo, 95% interval"],
         [[n + (" (used)" if n == main else ""), f"{(s := r['scores'][n])['log_loss']:.4f}", f"{s['brier']:.4f}", f"{s['accuracy']:.1%}", f"{s['calibration_error']:.3f}",
           "{1:+.4f} to {2:+.4f}".format(*r["against_elo"][n]) if n in r["against_elo"] else "the baseline"] for n in order], bold=order.index(main))
st.write(f"The rule was set before the scores were seen: lowest log loss wins, and between models within 0.001 the better calibrated one wins. That picked **{main.lower()}**. Below zero in the last column means better than Elo.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Can you trust its percentages?")
    cal = pd.DataFrame(r["calibration"][main], columns=["outcome", "bin", "forecasts", "given", "happened"])
    cal[["given", "happened"]] = cal[["given", "happened"]].mul(cal["forecasts"], axis=0)      # wins, draws and losses together
    cal = cal.groupby("bin")[["forecasts", "given", "happened"]].sum()
    cal[["given", "happened"]] = cal[["given", "happened"]].div(cal["forecasts"], axis=0)
    x, y, n = "given", "happened", "forecasts"
    line = alt.Chart(pd.DataFrame({"v": [0, 1]})).mark_line(strokeWidth=1.5, strokeDash=[6, 4], color=k["soft"]).encode(x="v:Q", y="v:Q")
    base = alt.Chart(cal).encode(x=alt.X(f"{x}:Q", title="Chance the model gave", axis=alt.Axis(format="%", tickCount=5), scale=alt.Scale(domain=[0, 1])),
                                 y=alt.Y(f"{y}:Q", title="How often it happened", axis=alt.Axis(format="%", tickCount=5), scale=alt.Scale(domain=[0, 1])),
                                 tooltip=[alt.Tooltip(x, format=".1%", title="Given"), alt.Tooltip(y, format=".1%", title="Happened"), alt.Tooltip(n, format=",", title="Forecasts")])
    ui.chart(line + base.mark_line(strokeWidth=2, color=k["accent"]) + base.mark_circle(size=90, color=k["accent"], stroke=k["bg"], strokeWidth=2, opacity=1), 340)
    st.caption("The dashed line is a perfect match. When the model says 70%, it should happen about 70% of the time.")
with right:
    st.subheader("What it relies on")
    imp = core.importance().rename("value").rename_axis("part").reset_index()
    ui.chart(alt.Chart(imp).mark_bar(size=18, cornerRadiusEnd=4, color=k["accent"]).encode(
        y=alt.Y("part:N", sort=None, title=None, axis=alt.Axis(labelLimit=230, grid=False)), x=alt.X("value:Q", title="Average size of SHAP value (log-odds)", axis=alt.Axis(tickCount=5)),
        tooltip=[alt.Tooltip("part", title="Input"), alt.Tooltip("value", format=".3f", title="Average size")]), 340)
    st.caption("This shows what the model leans on. It is not proof that these things cause wins. Related inputs, such as rating and recent results, share credit between them.")
st.subheader("Where it does well and badly")
names = [n for n in order if n != "Class frequencies"]
ui.table(["Kind of match", "Matches", *names], [[g, f"{v['matches']:,}", *(f"{v[n]:.3f}" for n in names)] for g, v in r["by_group"].items()])
finals = r["by_group"]["World Cup and continental finals"]
best = min(names, key=lambda n: finals[n])
st.caption(f"Log loss, lower is better. On World Cup and continental finals, {best} scored best ({finals[best]:.3f}) and the main model ({finals[main]:.3f}) was about level with Elo ({finals['Elo only']:.3f}). "
           f"That is {finals['matches']} matches, too few to be sure, and the choice was made on all matches as the rule said.")
with st.expander("How the forecast is made"):
    st.markdown("""
1. **Elo rating.** Every team has a rating that moves after each match, more for big matches and big wins.
2. **Other inputs.** Recent results, goals, rest, squad age and caps, and how each confederation has done against the others. Only things known before kick-off are used.
3. **Logistic regression** turns these into chances of a win, a draw and a loss.
4. **A Poisson goals model** gives the shape of the scorelines, scaled to agree with step 3.
5. **The simulator** draws a score for every match and plays the whole tournament thousands of times.
""")
    st.write("Settings were tuned on 2014 to 2019 and compared on 2020 to 10 June 2026. Tuned settings:")
    st.json(r["settings"], expanded=False)
