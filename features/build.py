"""One row per match, using only what was known before that day.

`Tracker.describe` reads the past and never changes it. `Tracker.learn` adds a
finished day. The same two calls serve training, the 2026 forecast and the app,
so a feature cannot mean one thing in training and another in use.
"""
from __future__ import annotations

import collections
import csv
import itertools
import sqlite3
from datetime import date as Date
from pathlib import Path

from data.teams import Teams
from features.elo import HOST, Elo, expected, load_config

FINALS = ("world_cup", "continental", "intercontinental")
IDS = ["match_id", "date", "home", "away", "competition", "competition_class"]
TARGETS = ["result_90", "home_score_90", "away_score_90"]
SIDE = ["elo", "played", "points5", "points10", "surprise10", "scored10", "conceded10", "attack10", "defence10",
        "rest_days", "matches_year", "confed_edge", "squad_age", "squad_caps", "squad_caps_known"]
SHARED = ["elo_diff", "elo_expected", "host", "host_known", "importance", "same_confederation"]
COLUMNS = IDS + SHARED + [f"{s}_{c}" for c in SIDE for s in ("home", "away")] + TARGETS


def read_matches(db: Path) -> list[dict]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(
        """SELECT match_id, date, h.name AS home, a.name AS away, home_score, away_score, home_score_90, away_score_90,
        result_90, competition, competition_class, host_side, usable, flag FROM matches
        JOIN teams h ON h.team_id = home_id JOIN teams a ON a.team_id = away_id ORDER BY date, match_id""")]
    con.close()
    return rows


def read_squads(db: Path) -> dict[tuple[str, str], dict]:
    """(competition, team) -> averages. A value needs at least 11 players who have it."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    out = {}
    for comp, team, size, age, n_age, caps, n_caps in con.execute(
            """SELECT competition, name, count(*), avg(age), count(age), avg(caps), count(caps)
            FROM squads JOIN teams USING (team_id) GROUP BY 1, 2"""):
        out[(comp, team)] = {"squad_age": age if n_age >= 11 else None, "squad_caps": caps if n_caps >= 11 else None,
                             "squad_caps_known": round(n_caps / size, 3)}
    con.close()
    return out


def by_day(matches: list[dict]):
    """(date, matches of that date), oldest first."""
    ordered = sorted(matches, key=lambda m: m["date"])
    return ((day, list(games)) for day, games in itertools.groupby(ordered, key=lambda m: m["date"]))


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


class Tracker:
    def __init__(self, config: dict | None = None, teams: Teams | None = None, squads: dict | None = None):
        self.teams = teams or Teams()
        self.config = config or load_config()
        self.elo = Elo(self.config, self.teams)
        self.squads = squads or {}
        self.recent = collections.defaultdict(lambda: collections.deque(maxlen=10))
        self.days = collections.defaultdict(list)
        self.played = collections.Counter()
        self.between = collections.defaultdict(lambda: collections.deque(maxlen=200))
        self.today = ""

    def _side(self, team: str, m: dict) -> dict:
        past = self.recent[team] if team in self.recent else ()
        last5 = list(past)[-5:]
        day = Date.fromisoformat(m["date"]).toordinal()
        days = self.days[team] if team in self.days else []
        conf = self.teams.confederation_on(team, m["date"])
        edge = self.between[conf] if conf in self.between else ()
        squad = self.squads.get((m["competition"], team), {}) if m["competition_class"] in FINALS else {}
        return {"elo": self.elo.rating(team), "played": self.played[team],
                "points5": _mean(g["points"] for g in last5), "points10": _mean(g["points"] for g in past),
                "surprise10": _mean(g["surprise"] for g in past),
                "scored10": _mean(g["scored"] for g in past), "conceded10": _mean(g["conceded"] for g in past),
                "attack10": _mean(g["attack"] for g in past), "defence10": _mean(g["defence"] for g in past),
                "rest_days": day - days[-1] if days else None,
                "matches_year": sum(day - d <= 365 for d in days[-40:]),
                "confed_edge": _mean(edge) if len(edge) >= 30 else None,
                "squad_age": squad.get("squad_age"), "squad_caps": squad.get("squad_caps"),
                "squad_caps_known": squad.get("squad_caps_known")}

    def describe(self, m: dict) -> dict:
        """Features for a match on a day that has not been learned yet."""
        if m["date"] <= self.today:
            raise ValueError(f"{m['date']} is already part of the past")
        home, away = self._side(m["home"], m), self._side(m["away"], m)
        host, diff = HOST[m["host_side"]], home["elo"] - away["elo"]
        conf = lambda team: self.teams.confederation_on(team, m["date"])
        out = {"elo_diff": diff, "elo_expected": expected(diff + host * self.config["home_advantage"]), "host": host,
               "host_known": int(m["host_side"] != "unknown"), "importance": self.config["weights"][m["competition_class"]],
               "same_confederation": int(conf(m["home"]) == conf(m["away"]))}
        for c in SIDE:
            out[f"home_{c}"], out[f"away_{c}"] = home[c], away[c]
        return out

    def learn(self, games: list[dict]) -> None:
        """Add one finished day. Only settled scores count, but any match uses up a rest day."""
        notes = []
        for m in games:
            if not m["usable"]:
                continue
            exp = self.elo.expected_home(m)
            for team, other, gf, ga, e in ((m["home"], m["away"], m["home_score"], m["away_score"], exp),
                                           (m["away"], m["home"], m["away_score"], m["home_score"], 1 - exp)):
                actual = 1.0 if gf > ga else 0.0 if gf < ga else 0.5
                rival = self.recent[other] if other in self.recent else ()
                concedes, scores = _mean(g["conceded"] for g in rival), _mean(g["scored"] for g in rival)
                notes.append((team, other, m["date"], {
                    "points": 3 if gf > ga else 1 if gf == ga else 0, "surprise": actual - e, "scored": gf, "conceded": ga,
                    # Goals compared with what this opponent usually allows and scores.
                    "attack": None if concedes is None else gf - concedes,
                    "defence": None if scores is None else ga - scores}))
        self.elo.update_day([m for m in games if m["usable"]])
        for team, other, day, note in notes:
            self.recent[team].append(note)
            self.played[team] += 1
            mine, theirs = self.teams.confederation_on(team, day), self.teams.confederation_on(other, day)
            if mine and theirs and mine != theirs:
                self.between[mine].append(note["surprise"])
        for m in games:
            if not m.get("flag"):              # a flagged match may not have happened that day
                for team in (m["home"], m["away"]):
                    self.days[team].append(Date.fromisoformat(m["date"]).toordinal())
            self.today = m["date"]


def build_features(matches: list[dict], squads: dict | None = None, config: dict | None = None,
                   teams: Teams | None = None) -> tuple[list[dict], Tracker]:
    tracker, rows = Tracker(config, teams, squads), []
    for _, games in by_day(matches):
        for m in games:
            if m["usable"]:
                rows.append({**{c: m[c] for c in IDS + TARGETS}, **tracker.describe(m)})
        tracker.learn(games)
    return rows, tracker


def write_features(rows: list[dict], path: Path) -> None:
    temp = path.with_suffix(".tmp")
    with open(temp, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, COLUMNS)
        writer.writeheader()
        for r in rows:
            writer.writerow({c: round(v, 5) if isinstance(v := r[c], float) else v for c in COLUMNS})
    temp.replace(path)
