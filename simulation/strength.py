"""Match forecasts for every possible pairing, from one saved model and one day's knowledge."""
from __future__ import annotations

import itertools
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression

from features.build import Tracker, by_day, read_matches, read_squads
from models.dataset import CUTOFF, inputs, load, swap
from models.zoo import GOALS

SCORES = "Poisson / Dixon-Coles"


def tracker_until(db: Path, last_day: str) -> Tracker:
    tracker = Tracker(squads=read_squads(db))
    for _, games in by_day([m for m in read_matches(db) if m["date"] <= last_day]):
        tracker.learn(games)
    return tracker


def describe_pairs(tracker: Tracker, pairs, date: str, competition: str, klass: str) -> pd.DataFrame:
    """Feature rows for (first, second, host side). Both teams are given equal rest."""
    rows = []
    for home, away, host in pairs:
        m = {"date": date, "home": home, "away": away, "host_side": host, "competition": competition, "competition_class": klass}
        row = {"home": home, "away": away, **tracker.describe(m)}
        row["home_rest_days"] = row["away_rest_days"] = 5
        rows.append(row)
    return pd.DataFrame(rows).astype({c: float for c in rows[0] if c not in ("home", "away")})


def score_grids(bundle: dict, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Scoreline chances after 90 minutes, and the expected goals of both sides.

    The scoreline model gives the shape. Its win, draw and loss totals are then scaled
    to the chosen model's probabilities, so both agree.
    """
    goals = bundle["models"][SCORES]
    lam, mu = goals.rates(df)
    grid = goals.score_matrix(df)
    neutral = (df["host"] == 0).to_numpy()
    if neutral.any():
        turned = goals.score_matrix(swap(df[neutral]))
        grid[neutral] = (grid[neutral] + turned.transpose(0, 2, 1)) / 2
    p = bundle["models"][bundle["chosen"]].predict(df)
    side = np.sign(GOALS[:, None] - GOALS[None, :])
    for k, sign in enumerate((1, 0, -1)):
        part = grid * (side == sign)
        grid = np.where(side == sign, part * (p[:, k] / part.sum((1, 2)))[:, None, None], grid)
    return grid, np.stack([lam, mu], 1)


def overtime_settings(root: Path, bundle: dict, last_day: str = CUTOFF) -> dict:
    """How extra time and shoot-outs went in real matches up to `last_day`."""

    known = {m["match_id"]: m for m in read_matches(root / "data/football.db") if m["date"] <= last_day}

    con = sqlite3.connect(f"file:{(root / 'data/football.db').as_posix()}?mode=ro", uri=True)
    extra = {i: (e, hp, ap) for i, e, hp, ap in con.execute("SELECT match_id, extra_time, home_pens, away_pens FROM matches")}
    con.close()
    df = load(root / "data/features.csv")
    df = df[df["match_id"].isin(known)].reset_index(drop=True)
    long = df[[bool(extra[i][0]) and known[i]["home_score_90"] is not None for i in df["match_id"]]]
    scored = sum(known[i]["home_score"] + known[i]["away_score"] - known[i]["home_score_90"] - known[i]["away_score_90"] for i in long["match_id"])
    lam, mu = bundle["models"][SCORES].rates(long)
    pens = df[[extra[i][1] is not None for i in df["match_id"]]]
    # load() may have turned a match round so that the host is first.
    won = np.array([(extra[i][1] > extra[i][2]) == (known[i]["home"] == h) for i, h in zip(pens["match_id"], pens["home"])])
    x = inputs(pens)[["edge"]].to_numpy() / 100
    both = np.vstack([x, -x]), np.concatenate([won, ~won])
    slope = float(LogisticRegression(fit_intercept=False).fit(*both).coef_[0, 0])
    return {"extra_time_share": float(scored / (lam.sum() + mu.sum())), "extra_time_matches": len(long),
            "shootout_slope": slope, "shootouts": len(pens),
            "favourite_shootout_wins": float(np.mean(won == (x[:, 0] > 0)))}


class Strength:
    """Lookup tables for all pairings of the given teams."""

    def __init__(self, bundle: dict, tracker: Tracker, teams: list[str], overtime: dict, date: str,
                 competition: str, klass: str = "world_cup", hosts=()):
        self.teams, self.index = teams, {t: i for i, t in enumerate(teams)}
        self.overtime, self.rows, pairs = overtime, {}, []
        for a, b in itertools.permutations(teams, 2):
            for host in ("neutral", "home") if a in hosts else ("neutral",):
                self.rows[(a, b, host == "home")] = len(pairs)
                pairs.append((a, b, host))
        df = describe_pairs(tracker, pairs, date, competition, klass)
        grid, self.rates = score_grids(bundle, df)
        self.grid = grid
        self.cumulative = np.cumsum(grid.reshape(len(grid), -1), 1)
        self.edge = inputs(df)["edge"].to_numpy()
        self.elo = {t: tracker.elo.rating(t) for t in teams}

    def row(self, a: str, b: str, country: str) -> tuple[int, bool]:
        """Table row for a match, and whether the sides had to be turned to put the host first."""
        if country == b and (b, a, True) in self.rows:
            return self.rows[(b, a, True)], True
        return self.rows[(a, b, country == a and (a, b, True) in self.rows)], False

    def result(self, a: str, b: str, country: str = "") -> np.ndarray:
        """Win, draw, loss after 90 minutes for a."""
        i, turned = self.row(a, b, country)
        g = self.grid[i]
        p = np.array([np.tril(g, -1).sum(), np.trace(g), np.triu(g, 1).sum()])
        return p[::-1] if turned else p

    def advance(self, a: str, b: str, country: str = "") -> float:
        """Chance that a goes through a knockout match, extra time and penalties included."""
        i, turned = self.row(a, b, country)
        win, draw = np.tril(self.grid[i], -1).sum(), np.trace(self.grid[i])
        x, y = (poisson.pmf(np.arange(13), r * self.overtime["extra_time_share"]) for r in self.rates[i])
        extra = np.outer(x, y)
        shootout = 1 / (1 + np.exp(-self.overtime["shootout_slope"] * self.edge[i] / 100))
        p = float(win + draw * (np.tril(extra, -1).sum() + np.trace(extra) * shootout))
        return 1 - p if turned else p
