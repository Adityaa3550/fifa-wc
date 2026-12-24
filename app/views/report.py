import streamlit as st

from app import core, ui

r = core.report_card()
main, s = r["model"], r["scores"]
elo, low, high = r["against_elo"][main]
st.title("2026 report card")
st.html('<p class="lede">The forecast saved for 10 June 2026 against the 104 matches that followed. It was compared once and nothing was retuned afterwards.</p>')
c = r["champion"]
ui.tiles([(f"chance given to {c['team']}, the champion (ranked {c['rank']})", f"{c['chance']:.1%}"), ("of 90-minute results picked correctly", f"{s[main]['accuracy']:.1%}"),
          ("of the teams that got through their group named", f"{r['rounds']['Round of 32']['forecast_top_teams_right']} of 32"), ("of the 4 semi-finalists named", f"{r['rounds']['Semi-finals']['forecast_top_teams_right']} of 4")])
st.subheader("Was it better than a simple rating?")
unclear = low < 0 < high
st.write(f"The main model’s log loss was {s[main]['log_loss']:.3f}, against {s['Elo only']['log_loss']:.3f} for the Elo rating alone. Lower is better. "
         + (f"The 95% interval for the difference runs from {low:+.3f} to {high:+.3f}, so 104 matches are too few to say which is really better. "
            if unclear else f"The 95% interval for the difference runs from {low:+.3f} to {high:+.3f}. ")
         + f"Elo picked more winners ({s['Elo only']['accuracy']:.1%})." * (s["Elo only"]["accuracy"] > s[main]["accuracy"]))
part = st.segmented_control("Matches", ["All 104", "Group stage", "Knockout"], default="All 104", required=True)
data = {"All 104": s, "Group stage": r["group_scores"], "Knockout": r["knockout_scores"]}[part]
order = sorted(data, key=lambda n: data[n]["log_loss"])
ui.table(["Model", "Log loss", "Brier score", "Correct", "Calibration error"],
         [[n + (" (main)" if n == main else ""), f"{data[n]['log_loss']:.3f}", f"{data[n]['brier']:.3f}", f"{data[n]['accuracy']:.1%}", f"{data[n]['calibration_error']:.3f}"] for n in order], bold=order.index(main))
st.caption("Log loss and Brier score punish confident mistakes. Class frequencies always gives the average share of wins, draws and losses, so it is the least a model should beat.")

st.subheader("Biggest misses")
teams = sorted(r["teams"], key=lambda t: t["rounds"] - t["expected_rounds"])
steps = ["went out in the group stage", "went out in the round of 32", "went out in the round of 16", "went out in the quarter-finals", "went out in the semi-finals", "lost the final", "won the title"]


def story(t: dict) -> str:
    games = [m for m in r["matches"] if t["team"] in (m["home"], m["away"]) and m["stage"] == "Group stage"]
    out, want, got = [], 0, 0
    for m in games:
        at_home = m["home"] == t["team"]
        p = m["chances"] if at_home else m["chances"][::-1]
        mine, theirs = (m["home_score"], m["away_score"]) if at_home else (m["away_score"], m["home_score"])
        want, got = want + 3 * p[0] + p[1], got + (3 if mine > theirs else mine == theirs)
        out.append(f"{'beat' if mine > theirs else 'lost to' if mine < theirs else 'drew with'} {m['away'] if at_home else m['home']} {mine}–{theirs}")
    return f"In the group they {', '.join(out[:-1])} and {out[-1]}: {got} points, against {want:.1f} expected."


left, right = st.columns(2, gap="large")
for col, title, rows in ((left, "Fell short of the forecast", teams[:5]), (right, "Went further than forecast", teams[::-1][:5])):
    with col:
        st.markdown(f"#### {title}")
        for t in rows:
            with st.container(border=True):
                st.html(f'<div style="display:flex;gap:14px;align-items:center">{ui.flag(t["team"], 56)}<div><b>{ui.esc(t["team"])}</b> {steps[t["rounds"]]}.<br>'
                        f'<span class="note">Chance of getting through the group {ui.pct(t["Round of 32"])}, of winning the title {ui.pct(t["Champion"])}.</span></div></div><p class="note" style="margin:.5rem 0 0">{ui.esc(story(t))}</p>')
st.write("With 48 teams, some misses are certain: a team given an 88% chance of getting through still goes out about one time in eight. These numbers show where the forecast missed. They cannot show why, because injuries, line-ups and tactics are not in the data.")

st.subheader("Most surprising results")
ui.table(["Match", "Score", "Stage", "Chance given to that result"],
         [[f"{ui.flag(m['home'], 24)} {ui.esc(m['home'])} v {ui.esc(m['away'])} {ui.flag(m['away'], 24)}", ui.score(m), m["stage"], f"{m['chance_of_result']:.0%}"] for m in sorted(r["matches"], key=lambda m: m["chance_of_result"])[:10]], left=(0, 2))
g = r["goals"]
st.write(f"Draws were not under-forecast by much: {g['draws']} matches were level after 90 minutes and the model expected {g['expected_draws']:.0f}. It rarely picks a draw as the single likeliest result, though, which it did in {g['draws_picked']} matches.")
st.subheader("Every team")
ui.table(["Team", "Got to", "Round of 32", "Quarter-finals", "Final", "Champion"], [[ui.team(t["team"]), t["finish"], *(ui.heat(t[k]) for k in ("Round of 32", "Quarter-finals", "Final", "Champion"))] for t in sorted(r["teams"], key=lambda t: (-t["rounds"], -t["Champion"]))], left=(0, 1))
with st.expander("How we know the forecast was not changed"):
    st.write(f"The forecast was made on {r['forecast_made_at'][:10]}, after the tournament, by a model trained only on matches up to 10 June 2026. The person building it had seen some 2026 results while checking the database, before the model was chosen. They were not used for tuning or for choosing the model.")
    st.code(f"{r['forecast_file']}\nsha256 {r['forecast_sha256']}")
