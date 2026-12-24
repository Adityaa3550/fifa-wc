"""Elo arithmetic, and proof that no feature can see the future."""
import random
from pathlib import Path

import pytest

from data.teams import Teams
from features.build import SHARED, SIDE, Tracker, build_features, read_matches, read_squads
from features.elo import Elo, expected, margin_factor

TEAMS = Teams()
CONFIG = {"weights": dict(world_cup=60, continental=50, intercontinental=50, world_cup_qualifier=40, continental_qualifier=40,
                          nations_league=40, other_tournament=30, friendly=20, unknown=20),
          "k_scale": 1.0, "home_advantage": 100, "start": 1500, "newcomer_drop": 200,
          "heirs": {"Russia": "Soviet Union"}}
DB = Path(__file__).resolve().parent.parent / "data/football.db"
FEATURES = SHARED + [f"{s}_{c}" for c in SIDE for s in ("home", "away")]


def game(date, home, hs, as_, away, klass="friendly", host="neutral", **extra):
    return {"match_id": f"{date}{home}", "date": date, "home": home, "away": away, "home_score": hs, "away_score": as_,
            "home_score_90": hs, "away_score_90": as_, "result_90": "H" if hs > as_ else "A" if hs < as_ else "D",
            "competition": "x", "competition_class": klass, "host_side": host, "usable": 1, "flag": None, **extra}


def features(rows):
    return {r["match_id"]: tuple(r[c] for c in FEATURES) for r in rows}


# ---- Elo
def test_elo_arithmetic():
    assert expected(0) == 0.5 and expected(400) == pytest.approx(10 / 11)
    assert [margin_factor(g) for g in (0, 1, -2, 3, 5)] == [1, 1, 1.5, 1.75, 2]
    elo = Elo(CONFIG, TEAMS)
    elo.update_day([game("2000-01-01", "Brazil", 1, 0, "Chile")])
    assert elo.ratings == {"Brazil": 1510, "Chile": 1490}


def test_home_win_moves_less_and_big_events_move_more():
    elo = Elo(CONFIG, TEAMS)
    at_home = elo.change(game("2000-01-01", "Brazil", 1, 0, "Chile", host="home"))
    away = elo.change(game("2000-01-01", "Brazil", 1, 0, "Chile", host="away"))
    assert at_home < 10 < away
    assert elo.change(game("2000-01-01", "Brazil", 1, 0, "Chile", "world_cup")) == 30


def test_former_teams_pass_on_their_rating():
    elo = Elo(CONFIG, TEAMS)
    elo.ratings["Soviet Union"] = 1800.0
    assert elo.rating("Russia") == 1800 and elo.rating("Ukraine") == 1650
    elo.ratings["Ukraine"] = 1700.0
    assert elo.rating("Ukraine") == 1700


def test_a_new_team_starts_below_its_confederation():
    elo = Elo(CONFIG, TEAMS)
    elo.ratings.update({t: 1600.0 for t in ("Spain", "Italy", "France", "Germany", "England")})
    assert elo.rating("Kosovo") == 1400 and elo.rating("Brazil") == 1500


# ---- features
def test_form_goals_and_rest():
    rows, _ = build_features([game("2000-01-01", "Brazil", 3, 1, "Chile"), game("2000-01-05", "Brazil", 0, 0, "Chile"),
                              game("2000-01-11", "Brazil", 1, 0, "Chile", "world_cup", "home")], config=CONFIG, teams=TEAMS)
    first, _, last = rows
    assert first["home_points5"] is None and first["home_rest_days"] is None
    assert (last["home_points5"], last["away_points5"], last["home_scored10"], last["home_rest_days"]) == (2, 0.5, 1.5, 6)
    assert last["home_attack10"] == pytest.approx(0 - 3)       # second game: 0 scored, Chile had allowed 3
    assert (last["host"], last["importance"]) == (1, 60)


def test_squads_only_for_the_finals_they_belong_to():
    squads = {("x", "Brazil"): {"squad_age": 27.0, "squad_caps": 30.0, "squad_caps_known": 1.0}}
    rows, _ = build_features([game("2000-01-01", "Brazil", 1, 0, "Chile", "world_cup"), game("2000-02-01", "Brazil", 1, 0, "Chile")],
                             squads, CONFIG, TEAMS)
    assert rows[0]["home_squad_age"] == 27 and rows[0]["away_squad_age"] is None and rows[1]["home_squad_age"] is None


def test_the_past_cannot_be_described_after_it_is_learned():
    tracker = Tracker(CONFIG, TEAMS)
    tracker.learn([game("2000-01-02", "Brazil", 1, 0, "Chile")])
    with pytest.raises(ValueError):
        tracker.describe(game("2000-01-02", "Peru", 1, 0, "Chile"))


def test_confederation_follows_the_date():
    assert [TEAMS.confederation_on("Australia", d) for d in ("2001-04-11", "2006-06-12")] == ["OFC", "AFC"]


# ---- leakage
def shuffled_future(matches, cut, seed=1):
    """The same matches, but every result from `cut` on is replaced and a third are dropped."""
    rng, out = random.Random(seed), []
    for m in matches:
        if m["date"] >= cut:
            if rng.random() < 0.33:
                continue
            m = {**m, "home_score": rng.randint(0, 9), "away_score": rng.randint(0, 9), "result_90": rng.choice("HDA")}
        out.append(m)
    return out


@pytest.mark.skipif(not DB.exists(), reason="needs data/football.db")
def test_changing_the_future_does_not_change_the_past():
    matches = [m for m in read_matches(DB) if m["date"] >= "1990"]
    squads = read_squads(DB)
    before = features(build_features(matches, squads, teams=TEAMS)[0])
    for cut in ("2014-06-12", "2026-06-11"):
        changed = shuffled_future(matches, cut)
        after = features(build_features(changed, squads, teams=TEAMS)[0])
        # Matches ON the cut day have changed scores too, yet their own features must not move.
        checked = [m["match_id"] for m in changed if m["date"] <= cut and m["usable"]]
        assert len(checked) > 10000 and all(before[i] == after[i] for i in checked)
        later = [m["match_id"] for m in changed if m["date"] > cut and m["usable"]]
        assert sum(before[i] != after[i] for i in later) > 0.9 * len(later)     # the test can detect a change
