import pandas as pd
import streamlit as st

from app import core, ui
from simulation.engine import ROUNDS

S = st.session_state
S.setdefault("locks", {})
st.title("Tournament simulator")
mode = st.segmented_control("Tournament", ["2026 World Cup", "A future World Cup"], default="2026 World Cup", required=True)
if mode == "2026 World Cup":
    fmt, strength = core.frozen_strength()
    which = "2026"
    st.html('<p class="lede">The real groups and bracket, with every team as strong as it was on 10 June 2026. Fix results and pick winners, then watch the chances move.</p>')
else:
    st.html('<p class="lede">The 2026 rules with new hosts, today’s team strength and a random draw. By default each confederation sends its best-rated teams. Bans and qualifying are not considered.</p>')
    table = core.ratings()
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    hosts = tuple(c1.multiselect("Hosts, up to 6", sorted(table.team), default=["Morocco", "Portugal", "Spain"], max_selections=6))
    S.setdefault("seed", 1)
    if c2.button("New draw", icon=":material/casino:", width="stretch"):
        S.seed += 1
    default = core.entrants(table, hosts)
    with st.expander("Change the 48 teams"):
        teams = st.multiselect("Teams", sorted(table.team), default=sorted(default), key=f"teams-{hosts}", max_selections=48)
    if len(teams) != 48 or not set(hosts) <= set(teams):
        st.info(f"Choose exactly 48 teams, hosts included. You have {len(teams)}.")
        st.stop()
    try:
        fmt, strength = core.future(tuple(sorted(teams)), hosts, S.seed, core.stamp())
    except ValueError:
        st.warning("These teams cannot be split into groups under the draw rules. Swap a few so that no confederation has too many.")
        st.stop()
    which = f"{hash((tuple(sorted(teams)), hosts, S.seed, core.stamp()))}"

locks = S.locks.setdefault(which, {"groups": {}, "knockout": {}})
version = S.setdefault("version", 0)
fixed = lambda: tuple(sorted(locks["groups"].items())) + tuple(sorted(locks["knockout"].items()))


def real(knockout: bool) -> None:
    groups, winners = core.real_results()
    locks["groups"], locks["knockout"] = dict(groups), {}
    if knockout:
        result, _ = core.run(fmt, strength, which, fixed())
        for _ in ROUNDS:
            for m in core.project(fmt, strength, result, locks["knockout"]):
                if frozenset(m["teams"]) in winners:
                    locks["knockout"][m["match"]] = winners[frozenset(m["teams"])]
    S.version += 1


def clear() -> None:
    locks["groups"], locks["knockout"] = {}, {}
    S.version += 1


bar = st.container(horizontal=True, vertical_alignment="center")
letters = list(fmt["groups"])


def controls() -> None:
    """Filled in after the scores are read, so the count is never one step behind."""
    if which == "2026":
        bar.button("Use real group results", on_click=real, args=(False,))
        bar.button("Use all real results", on_click=real, args=(True,))
    bar.button("Clear", on_click=clear, disabled=not (locks["groups"] or locks["knockout"]), icon=":material/undo:")
    bar.write(f"{len(locks['groups'])} group results and {len(locks['knockout'])} winners fixed")


with st.expander("Fix group results", icon=":material/lock:"):
    st.write("Type both scores to fix a match. Leave them empty to let the model play it.")
    letter = st.segmented_control("Group", letters, default="A", required=True)
    games = [m for m in fmt["group_matches"] if m["group"] == letter]
    if S.get("editing") != (which, letter, S.version) or f"edit-{S.get('opened')}" not in S:
        # The editor keeps its own edits, so it starts from a copy that stays still while one group is open.
        S.editing, S.start, S.opened = (which, letter, S.version), dict(locks["groups"]), S.get("opened", 0) + 1
    have = [S.start.get((m["home"], m["away"]), (None, None)) for m in games]
    frame = pd.DataFrame({"Team 1": [m["home"] for m in games], "Goals 1": pd.array([h[0] for h in have], dtype="Int64"),
                          "Goals 2": pd.array([h[1] for h in have], dtype="Int64"), "Team 2": [m["away"] for m in games],
                          "Model": [" / ".join(ui.pct(v) for v in strength.result(m["home"], m["away"], m["country"])) for m in games]})
    number = st.column_config.NumberColumn(min_value=0, max_value=20, step=1)
    edited = st.data_editor(frame, hide_index=True, width="stretch", disabled=["Team 1", "Team 2", "Model"], key=f"edit-{S.opened}",
                            column_config={"Goals 1": number, "Goals 2": number, "Model": st.column_config.TextColumn("Win / draw / loss")})
    for m, x, y in zip(games, edited["Goals 1"], edited["Goals 2"]):
        key = (m["home"], m["away"])
        if pd.notna(x) and pd.notna(y):
            locks["groups"][key] = (int(x), int(y))
        else:
            locks["groups"].pop(key, None)
controls()

result, shown = core.run(fmt, strength, which, fixed())


def picked() -> None:
    choice = S[f"bracket-{which}"].pick
    if choice and choice["team"]:
        locks["knockout"][int(choice["match"])] = choice["team"]
    elif choice:
        locks["knockout"].pop(int(choice["match"]), None)


st.subheader("Bracket")
st.html('<p class="note">Press a team to send it through, press again to undo. Teams you have not picked are the likeliest ones. '
        'The percentage is the chance of winning that match, extra time and penalties included.</p>')
ui.bracket(shown, f"bracket-{which}", picked)
stale = [m for m in locks["knockout"] if not next(x for x in shown if x["match"] == m)["picked"]]
if stale:
    st.caption(f"{len(stale)} of your picks are for teams that are not in this version of the bracket. They still count in the runs where the team gets there.")

st.subheader("Chance of reaching each round")
rows = result["teams"]
everyone = st.toggle("Show all 48 teams")
ui.table(["Team", *ROUNDS], [[ui.team(t["team"]), *(ui.heat(t[r]) for r in ROUNDS)] for t in (rows if everyone else rows[:16])])
st.caption("From 10,000 simulated tournaments, so small chances wobble a little. Strength stays fixed during a tournament, which probably makes favourites look slightly too strong. A pick counts only in the runs where that team is in that match.")
st.download_button("Download the table (CSV)", pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"), "simulation.csv", "text/csv", icon=":material/download:")

with st.expander("Groups"):
    by = {t["team"]: t for t in rows}
    cols = st.columns(2, gap="large")
    for i, (g, teams) in enumerate(fmt["groups"].items()):
        with cols[i % 2]:
            order = sorted(teams, key=lambda t: sum(p * by[t][f"group_{p}"] for p in (1, 2, 3, 4)))
            ui.table([f"Group {g}", "1st", "2nd", "3rd", "4th", "Through"], [[ui.team(t), *(ui.heat(by[t][f"group_{p}"]) for p in (1, 2, 3, 4)), ui.pct(by[t]["Round of 32"])] for t in order])
