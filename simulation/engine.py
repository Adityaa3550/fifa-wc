"""Play the whole tournament many times."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from models.zoo import GOALS
from simulation.rules import rank_group
from simulation.strength import Strength

ROUNDS = ["Round of 32", "Round of 16", "Quarter-finals", "Semi-finals", "Final", "Champion"]
FORMAT = Path(__file__).resolve().parent.parent / "config/worldcup2026.json"


def load_format(path: Path = FORMAT) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def round_of(match: int) -> int:
    """How many rounds a side has reached by playing this match (73-88 is the round of 32)."""
    return 0 if match <= 88 else 1 if match <= 96 else 2 if match <= 100 else 3 if match <= 102 else 4


def rank_all(teams: list[str], fixtures: list[tuple[str, str]], played: np.ndarray, ranking: dict) -> tuple[np.ndarray, np.ndarray]:
    """rank_group for every run at once. Returns (runs x 4 team positions best first, runs x 4 x 3 points, difference, goals).

    `played` is runs x 6 x 2 goals. The few runs where three teams tie and only
    some of them separate need the restart rule, and go through rank_group itself.
    """
    runs, n = len(played), len(teams)
    at = {t: i for i, t in enumerate(teams)}
    pair = np.zeros((runs, n, n, 3), int)                  # points, difference, goals of i against j
    for k, (h, a) in enumerate(fixtures):
        x, y = played[:, k, 0], played[:, k, 1]
        i, j = at[h], at[a]
        pair[:, i, j] = np.stack([3 * (x > y) + (x == y), x - y, x], 1)
        pair[:, j, i] = np.stack([3 * (y > x) + (x == y), y - x, y], 1)
    total = pair.sum(2)
    level = total[:, :, None, 0] == total[:, None, :, 0]
    among = (pair * level[..., None]).sum(2)
    better = np.array([-ranking[t] for t in teams])
    keys = [np.broadcast_to(better, (runs, n)), total[..., 2], total[..., 1], among[..., 2], among[..., 1], among[..., 0], total[..., 0]]
    order = np.lexsort(keys, axis=1)[:, ::-1]
    same = level & (among[:, :, None] == among[:, None, :]).all(3)
    tied, still = level.sum(2), same.sum(2)
    for r in np.flatnonzero(((tied > 2) & (still > 1) & (still < tied)).any(1)):
        results = [(h, a, int(x), int(y)) for (h, a), (x, y) in zip(fixtures, played[r])]
        order[r] = [at[t] for t in rank_group(teams, results, ranking)]
    return order, total


def _lookup(strength: Strength, country: str) -> tuple[np.ndarray, np.ndarray]:
    """strength.row for every pair of teams, as two square arrays."""
    store = strength.__dict__.setdefault("lookup", {})
    if country not in store:
        n = len(strength.teams)
        rows, turned = np.zeros((n, n), int), np.zeros((n, n), bool)
        for i, a in enumerate(strength.teams):
            for j, b in enumerate(strength.teams):
                if i != j:
                    rows[i, j], turned[i, j] = strength.row(a, b, country)
        store[country] = rows, turned
    return store[country]


def simulate(fmt: dict, strength: Strength, runs: int = 20000, seed: int = 2026, locked: dict | None = None) -> dict:
    """`locked` fixes results: {("Mexico", "South Africa"): (2, 0)} in the group stage, {match number: winner} after it.

    A fixed winner applies in the runs where that team is really in that match.
    """
    locked = locked or {}
    rng, ranking, width = np.random.default_rng(seed), fmt["fifa_ranking_june_2026"], len(GOALS)
    names, index = strength.teams, strength.index
    goals = {}
    for m in fmt["group_matches"]:
        key = (m["home"], m["away"])
        if key in locked:
            goals[key] = np.tile(np.array(locked[key]), (runs, 1))
            continue
        row, turned = strength.row(*key, m["country"])
        cell = np.minimum(np.searchsorted(strength.cumulative[row], rng.random(runs)), width * width - 1)
        score = np.stack([cell // width, cell % width], 1)
        goals[key] = score[:, ::-1] if turned else score

    letters = list(fmt["groups"])
    place = np.zeros((len(names), 4), int)
    reached = np.zeros((len(names), len(ROUNDS)), int)
    order, third = {}, np.zeros((runs, len(letters), 4), int)
    for g, teams in fmt["groups"].items():
        fixtures = [(m["home"], m["away"]) for m in fmt["group_matches"] if m["group"] == g]
        ranks, total = rank_all(teams, fixtures, np.stack([goals[f] for f in fixtures], 1), ranking)
        order[g] = np.array([index[t] for t in teams])[ranks]
        for p in range(4):
            place[:, p] += np.bincount(order[g][:, p], minlength=len(names))
        better = np.array([-ranking[t] for t in teams])
        third[:, letters.index(g)] = np.column_stack([total[np.arange(runs), ranks[:, 2]], better[ranks[:, 2]]])
    best = np.lexsort([third[..., k] for k in (3, 2, 1, 0)], axis=1)[:, ::-1][:, :8]
    through = np.zeros((runs, len(letters)), bool)
    np.put_along_axis(through, best, True, 1)
    third_through = np.zeros(len(names), int)
    for k, g in enumerate(letters):
        third_through += np.bincount(order[g][through[:, k], 2], minlength=len(names))
    # Which group's third team meets which group winner.
    code = through @ (1 << np.arange(len(letters)))
    table = {sum(1 << letters.index(g) for g in groups): row for groups, row in fmt["third_place_table"].items()}
    thirds = np.stack([order[g][:, 2] for g in letters], 1)

    winners, pairings = {}, {}
    for m in fmt["knockout"]:
        number, first, sides = m["match"], m["sides"][0], []
        for side in m["sides"]:
            if side[0] == "W":
                sides.append(winners[int(side[1:])])
            elif side[0] == "3":
                found, back = np.unique(code, return_inverse=True)
                group = np.array([letters.index(table[c][first]) for c in found])[back]
                sides.append(thirds[np.arange(runs), group])
            else:
                sides.append(order[side[1]][:, int(side[0]) - 1])
        a, b = sides
        won = _knockout(strength, a, b, m["country"], rng)
        if number in locked and locked[number] in index:
            pick = index[locked[number]]
            won = np.where(a == pick, True, np.where(b == pick, False, won))
        winners[number] = np.where(won, a, b)
        reached[:, round_of(number)] += np.bincount(a, minlength=len(names)) + np.bincount(b, minlength=len(names))
        pairs, counts = np.unique(np.minimum(a, b) * len(names) + np.maximum(a, b), return_counts=True)
        top = np.argsort(-counts, kind="stable")[:3]
        pairings[number] = [[sorted((names[pairs[i] // len(names)], names[pairs[i] % len(names)])), counts[i] / runs] for i in top]
    reached[:, 5] += np.bincount(winners[104], minlength=len(names))
    group_of = {t: g for g, ts in fmt["groups"].items() for t in ts}
    teams = [{"team": t, "group": group_of[t], "elo": round(strength.elo[t], 1),
              **{f"group_{p + 1}": float(place[i, p] / runs) for p in range(4)}, "third_and_through": float(third_through[i] / runs),
              **{r: float(reached[i, k] / runs) for k, r in enumerate(ROUNDS)}} for i, t in enumerate(names)]
    return {"runs": runs, "seed": seed, "teams": sorted(teams, key=lambda t: -t["Champion"]), "likely_pairings": pairings,
            "third_through": {g: float(through[:, k].mean()) for k, g in enumerate(letters)}}


def _knockout(strength: Strength, a: np.ndarray, b: np.ndarray, country: str, rng) -> np.ndarray:
    """True where side a goes through: 90 minutes, then extra time, then penalties."""
    runs, width = len(a), len(GOALS)
    look, flip = _lookup(strength, country)
    rows, turned = look[a, b], flip[a, b]
    draw = rng.random(runs)
    cell = np.empty(runs, int)
    for row in np.unique(rows):
        here = rows == row
        cell[here] = np.minimum(np.searchsorted(strength.cumulative[row], draw[here]), width * width - 1)
    margin = cell // width - cell % width
    level = margin == 0
    extra = rng.poisson(strength.rates[rows] * strength.overtime["extra_time_share"])
    margin = np.where(level, extra[:, 0] - extra[:, 1], margin)
    level = margin == 0
    shootout = 1 / (1 + np.exp(-strength.overtime["shootout_slope"] * strength.edge[rows] / 100))
    margin = np.where(level, np.where(rng.random(runs) < shootout, 1, -1), margin)
    return np.where(turned, margin < 0, margin > 0)


def project(fmt: dict, strength: Strength, result: dict, locked: dict | None = None) -> list[dict]:
    """One bracket to show: the likeliest group order, then your picks, or the favourite where you made none."""
    locked, rows = locked or {}, {t["team"]: t for t in result["teams"]}
    order = {g: sorted(ts, key=lambda t: sum(p * rows[t][f"group_{p}"] for p in (1, 2, 3, 4))) for g, ts in fmt["groups"].items()}
    through = "".join(sorted(sorted(order, key=lambda g: -result["third_through"][g])[:8]))
    allotted, winners, out = fmt["third_place_table"][through], {}, []
    for m in fmt["knockout"]:
        side = lambda s: (winners[int(s[1:])] if s[0] == "W" else order[allotted[m["sides"][0]]][2] if s[0] == "3"
                          else order[s[1]][int(s[0]) - 1])
        a, b = map(side, m["sides"])
        chance = strength.advance(a, b, m["country"])
        pick = locked.get(m["match"])
        picked = pick in (a, b)
        winners[m["match"]] = pick if picked else a if chance >= 0.5 else b
        out.append({"match": m["match"], "round": ROUNDS[round_of(m["match"])], "city": m["city"], "date": m["date"], "teams": [a, b],
                    "chances": [chance, 1 - chance], "winner": winners[m["match"]], "picked": picked})
    return out
