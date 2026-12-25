"""Data for the pages. Everything heavy is cached until the files change."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sqlite3
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from models.dataset import inputs, load, swap
from simulation.engine import load_format, project, simulate
from simulation.freeze import NAME
from simulation.strength import Strength, describe_pairs, overtime_settings, score_grids, tracker_until

ROOT = Path(__file__).resolve().parent.parent
DB, FEATURES, SAVED = ROOT / "data/football.db", ROOT / "data/features.csv", ROOT / "models/saved"
READY = ROOT / "data/ready"
PUBLIC = bool(os.environ.get("RENDER"))     # set by Render: a shared copy, so visitors cannot start a scrape
KINDS = {"World Cup": "world_cup", "Continental championship": "continental", "World Cup qualifier": "world_cup_qualifier",
         "Nations League": "nations_league", "Friendly": "friendly"}
CLASS_NAMES = {"world_cup": "World Cup", "continental": "Continental championship", "intercontinental": "Intercontinental cup",
               "world_cup_qualifier": "World Cup qualifier", "continental_qualifier": "Continental qualifier",
               "nations_league": "Nations League", "friendly": "Friendly", "other": "Other tournament", "unknown": "Not stated"}


def stamp() -> tuple:
    """Changes when a refresh puts new files in place, which empties the caches."""
    return tuple(int(p.stat().st_mtime) for p in (DB, FEATURES, SAVED / "live.joblib"))


def fingerprint() -> str:
    """Names the data and models by content, so results prepared for other files are never used."""
    h = hashlib.sha256()
    for p in (DB, FEATURES, SAVED / "live.joblib", SAVED / "frozen.joblib"):
        h.update(str(p.stat().st_size).encode())
        if p.suffix == ".joblib":
            h.update(p.read_bytes())
    return h.hexdigest()


def prepared(name: str, make):
    """A slow result saved by `python -m app.prepare`, or worked out now when there is none for these files."""
    path = READY / f"{name}.joblib"
    if path.exists():
        saved = joblib.load(path)
        if saved["for"] == fingerprint():
            return saved["value"]
    return make()


def sql(query: str, args=()) -> pd.DataFrame:
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(query, con, params=args)
    finally:
        con.close()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data
def _json(path: str, mtime: float) -> dict:
    return read_json(Path(path))


def saved_json(name: str) -> dict:
    path = ROOT / name
    return _json(str(path), path.stat().st_mtime)


frozen = lambda: saved_json(f"forecasts/{NAME}")
report_card = lambda: saved_json("reports/report_card_2026.json")
results = lambda: saved_json("models/saved/results.json")


@st.cache_resource(show_spinner="Loading the model and every team's form")
def _live(key: tuple):
    return prepared("live", make_live)


def make_live():
    bundle = joblib.load(SAVED / "live.joblib")
    return bundle, tracker_until(DB, "9999"), overtime_settings(ROOT, bundle, "9999")


live = lambda: _live(stamp())


@st.cache_resource(show_spinner="Loading the 10 June 2026 forecast")
def frozen_strength():
    return prepared("frozen", make_frozen)


def make_frozen():
    from simulation.freeze import prepare
    return prepare(ROOT)[1:3]


@st.cache_data
def _matches(key: tuple) -> pd.DataFrame:
    return prepared("matches", make_matches)


def make_matches() -> pd.DataFrame:
    df = sql("""SELECT match_id, date, h.name AS home, a.name AS away, home_score, away_score, home_pens, away_pens, extra_time,
        competition, competition_class, stage, venue, host_side, pages, score_status, usable,
        (SELECT source_url FROM match_sources s WHERE s.match_id = m.match_id LIMIT 1) AS source_url
        FROM matches m JOIN teams h ON h.team_id = home_id JOIN teams a ON a.team_id = away_id ORDER BY date DESC, match_id DESC""")
    df["kind"] = df["competition_class"].map(CLASS_NAMES).fillna(df["competition_class"])
    return df


matches = lambda: _matches(stamp())


@st.cache_data
def _ratings(key: tuple) -> pd.DataFrame:
    """Current teams with their rating now, best first."""
    bundle, tracker, _ = live()
    recent = (dt.date.fromisoformat(tracker.today) - dt.timedelta(days=4 * 365)).toordinal()
    rows = [{"team": t, "confederation": c, "elo": tracker.elo.rating(t), "played": tracker.played[t]}
            for t, c in sql("SELECT name, confederation FROM teams WHERE former = 0").itertuples(index=False)
            if tracker.played[t] and tracker.days[t][-1] >= recent]
    df = pd.DataFrame(rows).sort_values("elo", ascending=False).reset_index(drop=True)
    df["rank"] = df.index + 1
    return df


ratings = lambda: _ratings(stamp())


@st.cache_data
def _elo_history(key: tuple) -> pd.DataFrame:
    return prepared("elo_history", make_elo_history)


def make_elo_history() -> pd.DataFrame:
    df = pd.read_csv(FEATURES, usecols=["date", "home", "away", "home_elo", "away_elo"])
    sides = [df.rename(columns={f"{s}_elo": "elo", s: "team"})[["date", "team", "elo"]] for s in ("home", "away")]
    out = pd.concat(sides).sort_values("date")
    out["date"] = pd.to_datetime(out["date"])
    return out


elo_history = lambda: _elo_history(stamp())


def predict(home: str, away: str, venue: str, klass: str) -> dict:
    """Forecast one match tomorrow. `venue` is neutral, home or away."""
    bundle, tracker, overtime = live()
    day = (dt.date.fromisoformat(tracker.today) + dt.timedelta(days=1)).isoformat()
    turned = venue == "away"
    first, second = (away, home) if turned else (home, away)
    df = describe_pairs(tracker, [(first, second, "neutral" if venue == "neutral" else "home")], day, "", klass)
    grid, rates = score_grids(bundle, df)
    p = bundle["models"][bundle["chosen"]].predict(df)[0]
    others = {n: m.predict(df)[0] for n, m in bundle["models"].items() if n != bundle["chosen"]}
    grid, rates = grid[0], rates[0]
    parts = contributions(bundle["models"][bundle["chosen"]], df).iloc[0]
    if turned:
        grid, rates, p, parts = grid.T, rates[::-1], p[::-1], -parts
        others = {n: q[::-1] for n, q in others.items()}
    return {"p": p, "grid": grid, "goals": rates, "others": others, "parts": parts, "features": df.iloc[0], "turned": turned}


GROUPED = {
    "Rating gap and home advantage": ["edge", "abs_edge", "host", "host_known"],
    "Recent results": ["d_points5", "d_points10", "d_surprise10", "d_matches_year"],
    "Goals scored and conceded": ["home_attack10", "home_defence10", "away_attack10", "away_defence10"],
    "How their confederation has done": ["d_confed_edge", "same_confederation"],
    "Squad age and experience": ["d_squad_age", "d_squad_caps", "squads_known"],
    "Rest": ["d_rest"],
    "Type of match and overall level": ["importance", "elo_mean", "least_played"],
}


def contributions(model, df: pd.DataFrame) -> pd.DataFrame:
    """SHAP values for "first team wins" against "second team wins", in log-odds, by group of inputs.

    For a linear model the SHAP value of an input is weight x (value - average), so it is
    worked out exactly here. At a neutral venue both team orders are averaged, as in the forecast.
    """
    scaler, classifier = model.model.steps[0][1], model.model.steps[-1][1]
    weights = classifier.coef_[0] - classifier.coef_[2]
    part = lambda d: (inputs(d) - scaler.mean_) / scaler.scale_ * weights
    values = part(df)
    neutral = (df["host"] == 0).to_numpy()
    if neutral.any():
        values[neutral] = (values[neutral] - part(swap(df[neutral]))) / 2
    return pd.DataFrame({name: values[cols].sum(axis=1) for name, cols in GROUPED.items()})


@st.cache_data(show_spinner="Working out what the model relies on")
def _importance(key: tuple) -> pd.Series:
    return prepared("importance", make_importance)


def make_importance() -> pd.Series:
    bundle = joblib.load(SAVED / "frozen.joblib")
    df = load(FEATURES)
    df = df[(df["date"] >= "2020-01-01") & (df["date"] <= bundle["trained_to"])]
    return contributions(bundle["models"][bundle["chosen"]], df).abs().mean().sort_values(ascending=False)


importance = lambda: _importance(stamp())


# ---------------------------------------------------------------- tournaments

SLOTS = {"AFC": 8, "CAF": 9, "CONCACAF": 6, "CONMEBOL": 6, "OFC": 1, "UEFA": 16}     # places in 2026, before two play-off places


def entrants(table: pd.DataFrame, hosts: tuple[str, ...]) -> list[str]:
    """The best-rated teams for each confederation's places, hosts first, then the best two left over."""
    chosen = list(hosts)
    for conf, places in SLOTS.items():
        own = table[table["confederation"] == conf]["team"].tolist()
        have = [t for t in chosen if t in own]
        chosen += [t for t in own if t not in have][:max(places - len(have), 0)]
    chosen += [t for t in table["team"] if t not in chosen][:48 - len(chosen)]
    return chosen[:48]


def draw(table: pd.DataFrame, teams: list[str], hosts: tuple[str, ...], seed: int) -> dict[str, list[str]]:
    """Twelve groups from four pots. At most one team per confederation in a group, two for UEFA."""
    info = table.set_index("team")
    ranked = list(hosts) + sorted((t for t in teams if t not in hosts), key=lambda t: -info.loc[t, "elo"])
    conf, letters, rng = info["confederation"].to_dict(), "ABCDEFGHIJKL", np.random.default_rng(seed)
    for limit in (2, 3, 4):                         # looser only if the mix of teams leaves no other way
        for _ in range(300):
            groups, ok = {g: [] for g in letters}, True
            for pot in range(4):
                left = [ranked[12 * pot:][:12][i] for i in rng.permutation(12)]
                fits = lambda t, g: sum(conf[x] == conf[t] for x in groups[g]) < (limit if conf[t] == "UEFA" else limit - 1)
                left = _place(left, list(letters), fits)
                if left is None:
                    ok = False
                    break
                for g, t in left.items():
                    groups[g].append(t)
            if ok:
                return groups
    raise ValueError("no valid draw was found for these teams")


def _place(teams: list[str], groups: list[str], fits) -> dict | None:
    """Match each team to one group, moving earlier teams when needed."""
    owner = {}

    def seat(t, tried):
        for g in groups:
            if g not in tried and fits(t, g):
                tried.add(g)
                if g not in owner or seat(owner[g], tried):
                    owner[g] = t
                    return True
        return False
    return owner if all(seat(t, set()) for t in teams) else None


def future_format(groups: dict[str, list[str]], hosts: tuple[str, ...], elo: dict[str, float]) -> dict:
    """The 2026 rules with other teams. Hosts play group matches at home, knockout matches are neutral."""
    base = load_format()
    fixtures = [{"group": g, "home": t[i], "away": t[j], "date": "", "venue": "", "city": "",
                 "country": next((h for h in hosts if h in (t[i], t[j])), "")}
                for g, t in groups.items() for i, j in ((0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2))]
    ranked = sorted(elo, key=lambda t: -elo[t])
    return {**base, "groups": groups, "group_matches": fixtures, "fifa_ranking_june_2026": {t: i + 1 for i, t in enumerate(ranked)},
            "knockout": [{**m, "country": "", "city": "neutral venue", "date": ""} for m in base["knockout"]]}


@st.cache_resource(show_spinner="Preparing the teams", max_entries=6)
def future(teams: tuple[str, ...], hosts: tuple[str, ...], seed: int, key: tuple):
    bundle, tracker, overtime = live()
    groups = draw(ratings(), list(teams), hosts, seed)
    elo = {t: tracker.elo.rating(t) for t in teams}
    day = (dt.date.fromisoformat(tracker.today) + dt.timedelta(days=1)).isoformat()
    return future_format(groups, hosts, elo), Strength(bundle, tracker, list(teams), overtime, day, "", hosts=hosts)


@st.cache_data(show_spinner="Playing the tournament 10,000 times", max_entries=60)
def run(_fmt: dict, _strength, which: str, locked: tuple, runs: int = 10000) -> tuple[dict, list]:
    fixed = dict(locked)
    result = simulate(_fmt, _strength, runs, locked=fixed)
    return result, project(_fmt, _strength, result, fixed)


@st.cache_data
def real_results() -> tuple[dict, dict]:
    """(group scores, knockout winners by pair of teams) of the real 2026 tournament."""
    rows = report_card()["matches"]
    groups = {(m["home"], m["away"]): (m["home_score"], m["away_score"]) for m in rows if m["stage"] == "Group stage"}
    winners = {}
    for m in rows:
        if m["stage"] not in ("Group stage", "Third place"):
            gap = m["home_score"] - m["away_score"] or (m["home_pens"] or 0) - (m["away_pens"] or 0)
            winners[frozenset((m["home"], m["away"]))] = m["home"] if gap > 0 else m["away"]
    return groups, winners
