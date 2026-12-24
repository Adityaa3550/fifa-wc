"""Team names: one official name for every national side, with former countries kept explicit."""
from __future__ import annotations

import functools
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "teams.yaml"


class Teams:
    def __init__(self, path: Path = CONFIG):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.confederation = {t: (c if c != "none" else None) for c, names in spec["teams"].items() for t in names}
        self.former = spec["former"]
        self.confederation.update({t: v["confederation"] for t, v in self.former.items()})
        self.aliases = {self._tidy(k): v for k, v in spec["aliases"].items()}
        self.dated = spec["dated"]
        self.moved = spec["moved"]
        self.ireland = spec["ireland"]
        unknown = {v for v in self.aliases.values()} | {d["team"] for d in self.dated}
        unknown -= set(self.confederation)
        if unknown:
            raise ValueError(f"aliases point to teams that are not listed: {sorted(unknown)}")

    def confederation_on(self, team: str, date: str) -> str | None:
        move = self.moved.get(team)
        return move["was"] if move and date < str(move["until"]) else self.confederation.get(team)

    @staticmethod
    def _tidy(name: str) -> str:
        return " ".join((name or "").replace("’", "'").split())

    @functools.lru_cache(maxsize=None)
    def resolve(self, name: str, date: str = "") -> str | None:
        """The official team name, or None when this is not a senior national side."""
        name = self._tidy(name)
        for rule in self.dated:
            if rule["name"] == name and date and str(rule.get("from", "0")) <= date < str(rule.get("to", "9999")):
                return rule["team"]
        if name in self.confederation:
            return name
        return self.aliases.get(name)

    def pair(self, home: str, away: str, date: str = "", page: str = "") -> tuple[str | None, str | None]:
        """Resolve both sides of one match together, which settles the name Ireland."""
        sides = [self.resolve(home, date), self.resolve(away, date)]
        for i, raw in enumerate((home, away)):
            if self._tidy(raw) == "Ireland":
                belfast = (not date or date < str(self.ireland["from"]) or "Northern_Ireland" in page
                           or sides[1 - i] in self.ireland["british"])
                if "Ireland_national_football_team_(FAI)" in page or "Republic_of_Ireland" in page:
                    belfast = False
                sides[i] = "Northern Ireland" if belfast else "Republic of Ireland"
        return sides[0], sides[1]
