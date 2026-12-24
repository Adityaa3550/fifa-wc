"""Which country was a match played in? That decides home, away or neutral.

A venue often ends in a country name. When it ends in a city, the city is looked
up in the other scraped rows that do say whose home ground it is. Nothing is
guessed: without evidence the answer is None ("unknown").
"""
from __future__ import annotations

import collections
import re
from pathlib import Path

import yaml

from data.teams import Teams

CONFIG = Path(__file__).resolve().parent.parent / "config" / "places.yaml"
MARK = re.compile(r"\((H|A|N)\)\s*$")


class Places:
    def __init__(self, teams: Teams, path: Path = CONFIG):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.teams, self.countries = teams, spec["countries"]
        self.states = set(spec["us_states"])
        self.cities: dict[str, set[str]] = {}

    @staticmethod
    def parts(text: str) -> list[str]:
        text = re.sub(r"\s*\(([^()]{4,})\)\s*$", r", \1", text or "")       # "Cairo (Egypt)"
        return [p.strip() for p in MARK.sub("", text).split(",") if p.strip()]

    def country(self, text: str, date: str) -> str | None:
        parts = self.parts(text)
        if not parts:
            return None
        last = parts[-1]
        if last in self.countries:
            return self.countries[last]
        if last in self.states and len(parts) > 1:
            return "United States"
        # "Stadium, Luxembourg" could be the city, but the answer is the same.
        return self.teams.resolve(last, date)

    def _names(self, text: str, date: str) -> list[str]:
        """City first, then the ground, without the country."""
        parts = self.parts(text)
        if parts and (self.country(text, date) or parts[-1] in self.countries):
            parts = parts[:-1]
        return [p.lower() for p in reversed(parts)]

    def learn(self, rows: list[dict]) -> None:
        """Collect which teams play at home in which city, from rows that say so."""
        firm = collections.defaultdict(collections.Counter)
        listed = collections.defaultdict(collections.Counter)
        for r in rows:
            host = self.country(r["location"] or r["venue"], r["date"])
            side = self.stated_side(r)
            for city in self._names(r["location"] or r["venue"], r["date"]):
                if host:
                    firm[city][host] += 1
                elif side in ("home", "away"):
                    firm[city][r["h"] if side == "home" else r["a"]] += 1
                elif r["qualifier"] == "True":
                    listed[city][r["h"]] += 1       # qualifying lists name the home side first
        for city in firm.keys() | listed.keys():
            total = sum(firm[city].values())
            hosts = {t for t, n in firm[city].items() if n >= 2 and n / total >= 0.05}
            top = listed[city].most_common(1)
            if not hosts and top and top[0][1] >= 3 and top[0][1] / sum(listed[city].values()) >= 0.7:
                hosts = {top[0][0]}
            if 0 < len(hosts) <= 3:            # "National Stadium" says nothing
                self.cities[city] = hosts

    @staticmethod
    def stated_side(r: dict) -> str | None:
        """Home, away or neutral when the page itself says it."""
        mark = MARK.search(r["location"] or "")
        if mark and r["page_team"] in (r["h"], r["a"]):
            if mark[1] == "N":
                return "neutral"
            own = "home" if r["page_team"] == r["h"] else "away"
            return own if mark[1] == "H" else {"home": "away", "away": "home"}[own]
        if r["neutral"] == "True":
            return "neutral"
        if r["neutral"] == "False" and r["side_known"] == "True":
            return "home"
        return None

    def side(self, r: dict) -> str | None:
        """'home', 'away' or 'neutral' for one row, or None when it cannot be told."""
        text = r["location"] or r["venue"]
        host = self.country(text, r["date"])
        if host:
            return "home" if host == r["h"] else "away" if host == r["a"] else "neutral"
        stated = self.stated_side(r)
        hosts = next((self.cities[n] for n in self._names(text, r["date"]) if n in self.cities), None)
        # Some lists call every tournament match neutral, even for the host nation.
        if stated and not (stated == "neutral" and hosts and {r["h"], r["a"]} & hosts):
            return stated
        if hosts:
            return "home" if r["h"] in hosts else "away" if r["a"] in hosts else "neutral"
        return None
