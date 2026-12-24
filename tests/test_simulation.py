"""Tournament rules with known answers, and the bookkeeping of the simulator."""

import numpy as np
import pytest

from simulation.engine import ROUNDS, _knockout, load_format, rank_all, simulate
from simulation.extract import check
from simulation.freeze import freeze
from simulation.rules import best_thirds, rank_group, table

RANK = {"A": 4, "B": 3, "C": 2, "D": 1}
FMT = load_format()
TEAMS = [t for g in FMT["groups"].values() for t in g]


def test_table():
    assert table("AB", [("A", "B", 3, 1)]) == {"A": (3, 2, 3), "B": (0, -2, 1)}


def test_head_to_head_comes_before_goal_difference():
    # A and B both have 6 points. B has the far better goal difference, but A beat B.
    results = [("A", "B", 1, 0), ("A", "C", 0, 1), ("A", "D", 1, 0), ("B", "C", 5, 0), ("B", "D", 5, 0), ("C", "D", 0, 0)]
    assert rank_group("ABCD", results, RANK)[:2] == ["A", "B"]


def test_three_way_tie_uses_goals_among_the_tied():
    # A, B and C beat each other in a circle and all beat D.
    results = [("A", "B", 3, 0), ("B", "C", 1, 0), ("C", "A", 1, 0), ("A", "D", 1, 0), ("B", "D", 9, 0), ("C", "D", 1, 0)]
    assert rank_group("ABCD", results, RANK) == ["A", "C", "B", "D"]


def test_the_procedure_restarts_for_teams_still_level():
    # In the circle A drops out on goal difference (-2). B and C stay level on +1 with 3 goals each, so only
    # their own match counts next. B won it, although C has the far better goal difference overall.
    results = [("A", "B", 2, 1), ("B", "C", 2, 0), ("C", "A", 3, 0), ("A", "D", 1, 0), ("B", "D", 1, 0), ("C", "D", 9, 0)]
    among = table("ABC", results)
    assert among["B"] == among["C"] == (3, 1, 3) and among["A"] == (3, -2, 2)
    assert rank_group("ABCD", results, RANK) == ["B", "C", "A", "D"]


def test_last_resort_is_the_fifa_ranking():
    draws = [(a, b, 0, 0) for a, b in ("AB", "AC", "AD", "BC", "BD", "CD")]
    assert rank_group("ABCD", draws, RANK) == ["D", "C", "B", "A"]


def test_best_thirds_use_points_then_difference_then_goals_then_ranking():
    thirds = {g: (g, (4, 0, 3)) for g in "ABCDEF"}
    thirds.update(G=("G", (3, 5, 9)), H=("H", (3, 1, 2)), I=("I", (3, 1, 3)), J=("J", (3, 1, 2)), K=("K", (2, 0, 0)), L=("L", (0, -9, 0)))
    ranking = {g: i for i, g in enumerate("ABCDEFGHIJKL")}
    assert best_thirds(thirds, ranking) == list("ABCDEFGI")
    thirds["G"] = ("G", (1, 0, 0))
    assert best_thirds(thirds, ranking) == list("ABCDEFHI")


def test_format_is_complete():
    check(FMT)


class Even:
    """Every match has the same scoreline chances, unless a team is made unbeatable."""
    def __init__(self, best=None, level=False):
        self.teams, self.index, self.best = TEAMS, {t: i for i, t in enumerate(TEAMS)}, best
        flat = np.zeros((13, 13))
        flat[:3, :3] = np.eye(3) / 3 if level else 1 / 9
        win = np.zeros((13, 13))
        win[2, 0] = 1
        grids = np.stack([flat, win])
        self.cumulative = np.cumsum(grids.reshape(2, -1), 1)
        self.rates, self.edge = np.full((2, 2), 1.2), np.zeros(2)
        self.overtime = {"extra_time_share": 0.2, "shootout_slope": 0.1}
        self.elo = dict.fromkeys(TEAMS, 1500.0)

    def row(self, a, b, country):
        return (1, False) if a == self.best else (1, True) if b == self.best else (0, False)


def test_every_round_has_the_right_number_of_teams():
    r = simulate(FMT, Even(), runs=300)
    total = lambda k: sum(t[k] for t in r["teams"])
    assert [round(total(k), 6) for k in ROUNDS] == [32, 16, 8, 4, 2, 1]
    assert [round(total(f"group_{p}"), 6) for p in (1, 2, 3, 4)] == [12] * 4 and round(total("third_and_through"), 6) == 8
    for t in r["teams"]:
        steps = [t[k] for k in ROUNDS]
        assert steps == sorted(steps, reverse=True)
        assert t["Round of 32"] == pytest.approx(t["group_1"] + t["group_2"] + t["third_and_through"])


def test_an_unbeatable_team_always_wins_from_either_side():
    for best in ("Mexico", "Cape Verde"):
        top = simulate(FMT, Even(best), runs=100)["teams"][0]
        assert top["team"] == best and top["Champion"] == top["group_1"] == 1


def test_same_seed_same_result_and_locks_hold():
    a, b = (simulate(FMT, Even(), runs=200, seed=5) for _ in range(2))
    assert a == b
    qatar = {(m["home"], m["away"]): (0, 5) if m["away"] == "Qatar" else (5, 0) for m in FMT["group_matches"] if "Qatar" in (m["home"], m["away"])}
    locked = simulate(FMT, Even(), runs=200, locked={**qatar, 85: "Qatar"})
    team = next(t for t in locked["teams"] if t["team"] == "Qatar")
    assert team["group_1"] == 1 and team["Round of 16"] == 1


def test_level_knockout_matches_always_find_a_winner():
    won = _knockout(Even(level=True), np.zeros(4000, int), np.ones(4000, int), "", np.random.default_rng(0))
    assert 0.45 < won.mean() < 0.55


def test_a_frozen_forecast_is_never_overwritten(tmp_path):
    (tmp_path / "forecasts").mkdir()
    (tmp_path / "forecasts/wc2026_frozen_2026-06-10.json").write_text("{}")
    with pytest.raises(FileExistsError):
        freeze(tmp_path)


def test_the_fast_ranking_agrees_with_the_plain_rules():
    fixtures = [tuple(p) for p in ("AB", "AC", "AD", "BC", "BD", "CD")]
    played = np.random.default_rng(1).integers(0, 3, (4000, 6, 2))
    order, _ = rank_all(list("ABCD"), fixtures, played, RANK)
    for r in range(len(played)):
        results = [(h, a, int(x), int(y)) for (h, a), (x, y) in zip(fixtures, played[r])]
        assert ["ABCD"[i] for i in order[r]] == rank_group("ABCD", results, RANK)
