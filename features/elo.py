"""Elo ratings built only from the scraped matches."""
from __future__ import annotations

from pathlib import Path

import yaml

from data.teams import Teams

CONFIG = Path(__file__).resolve().parent.parent / "config" / "elo.yaml"
HOST = {"home": 1, "away": -1, "neutral": 0, "unknown": 0}


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def margin_factor(goals: int) -> float:
    """Bigger wins move the ratings more, with a shrinking effect."""
    goals = abs(goals)
    return 1.0 if goals <= 1 else 1.5 if goals == 2 else (11 + goals) / 8


def expected(diff: float) -> float:
    return 1 / (1 + 10 ** (-diff / 400))


class Elo:
    def __init__(self, config: dict | None = None, teams: Teams | None = None):
        self.config = config or load_config()
        teams = teams or Teams()
        self.ratings: dict[str, float] = {}
        self.confederation = teams.confederation
        self.parent = {s: old for old, v in teams.former.items() for s in v["successors"]}

    def newcomer(self, team: str) -> float:
        """Below the present average of its confederation, once that has five rated teams."""
        conf = self.confederation.get(team)
        group = [r for t, r in self.ratings.items() if self.confederation.get(t) == conf]
        if len(group) < 5:
            return self.config["start"]
        return sum(group) / len(group) - self.config["newcomer_drop"]

    def rating(self, team: str) -> float:
        if team in self.ratings:
            return self.ratings[team]
        old = self.parent.get(team)
        if old in self.ratings:
            if self.config["heirs"].get(team) == old:
                return self.ratings[old]
            return (self.ratings[old] + self.newcomer(team)) / 2
        return self.newcomer(team)

    def expected_home(self, m: dict) -> float:
        edge = self.config["home_advantage"] * HOST[m["host_side"]]
        return expected(self.rating(m["home"]) - self.rating(m["away"]) + edge)

    def change(self, m: dict) -> float:
        """Points the first team gains. A shoot-out counts as a draw."""
        goals = m["home_score"] - m["away_score"]
        actual = 1.0 if goals > 0 else 0.0 if goals < 0 else 0.5
        k = self.config["weights"][m["competition_class"]] * self.config["k_scale"]
        return k * margin_factor(goals) * (actual - self.expected_home(m))

    def update_day(self, matches: list[dict]) -> None:
        """All matches of one day use the ratings from before that day."""
        changes = [(m, self.change(m)) for m in matches]
        for m in matches:
            for team in (m["home"], m["away"]):
                self.ratings[team] = self.rating(team)
        for m, points in changes:
            self.ratings[m["home"]] += points
            self.ratings[m["away"]] -= points
