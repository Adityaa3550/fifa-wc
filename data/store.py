"""Write the cleaned data to SQLite. The old file is replaced only after a complete build."""
from __future__ import annotations

import collections
import os
import re
import sqlite3
import unicodedata
from datetime import date as Date
from pathlib import Path

from data.teams import Teams

SCHEMA = Path(__file__).with_name("schema.sql")
SURE = ("agreed", "single_source", "majority", "tournament_page")


def usable(m: dict) -> bool:
    """Good enough to learn from: a settled score and no contradiction."""
    return m["score_status"] in SURE and not m["flag"]


def _player_key(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def _whole(text: str) -> int | None:
    return int(text) if re.fullmatch(r"\d+", text or "") else None


def _day(text: str | None) -> Date | None:
    """A full date, or None for an empty, partial or impossible one."""
    try:
        return Date.fromisoformat(text or "")
    except ValueError:
        return None


def squad_rows(raw: list[dict], teams: Teams, starts: dict[str, str]) -> tuple[list[tuple], list[tuple], dict]:
    """Players and squad entries. A person is a name plus a birth date; without one, a name in one team."""
    players, entries, notes = {}, {}, collections.Counter()
    for r in raw:
        start = starts.get(r["competition"], "")
        team = teams.resolve(r["team"], start or "2000-01-01")
        if not team:
            notes["team not recognised"] += 1
            continue
        name = re.sub(r"\s*[*†‡]+$", "", r["player"]).strip()
        born = r["date_of_birth"] or None
        if born and not _day(born):
            notes["incomplete or impossible birth date, not used"] += 1
            born = None
        age = round((_day(start) - _day(born)).days / 365.25, 2) if start and born else None
        if age is not None and not 13 <= age <= 50:
            notes["birth date does not fit the tournament"] += 1
            born = age = None
        key = (_player_key(name), born or team)
        pid = players.setdefault(key, (len(players) + 1, name, born))[0]
        if (r["competition"], team, pid) in entries:
            notes["player listed twice in one squad"] += 1
            continue
        entries[(r["competition"], team, pid)] = (
            r["competition"], team, pid, start or None, _whole(r["shirt_number"]), r["position"] or None,
            _whole(r["caps"]), _whole(r["goals"]), r["club"] or None, age,
            r["source_url"], r["source_revision"], r["scraped_at"])
    return list(players.values()), list(entries.values()), dict(notes)


def write(path: Path, teams: Teams, cleaned: dict, raw_squads: list[dict], log: list[dict]) -> dict:
    ids = {name: i for i, name in enumerate(sorted(teams.confederation), 1)}
    starts = {}
    for m in cleaned["matches"]:
        if m["competition_class"] in ("world_cup", "continental", "intercontinental", "nations_league"):
            starts.setdefault(m["competition"], m["date"])
    players, squads, notes = squad_rows(raw_squads, teams, starts)
    temp = path.with_suffix(".building.db")
    temp.unlink(missing_ok=True)
    db = sqlite3.connect(temp)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA.read_text(encoding="utf-8"))
        def add(table, rows):
            rows = list(rows)
            if rows:
                db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
        add("teams", ((i, n, teams.confederation[n], int(n in teams.former), teams.former.get(n, {}).get("last"),
                       ", ".join(teams.former.get(n, {}).get("successors", [])) or None) for n, i in ids.items()))
        names, matches, sources = collections.Counter(), [], []
        for mid, m in enumerate(cleaned["matches"], 1):
            matches.append((mid, m["date"], ids[m["home"]], ids[m["away"]], m["home_score"], m["away_score"],
                            m["home_score_90"], m["away_score_90"], m["extra_time"], m["home_pens"], m["away_pens"],
                            m["result_90"], m["result_90_basis"], m["competition"], m["competition_class"], m["stage"],
                            m["venue"], m["host_side"], None if m["host_side"] == "unknown" else int(m["host_side"] == "neutral"),
                            m["score_status"], m["pages"], ", ".join(m["other_dates"]) or None, m["flag"], int(usable(m))))
            for r in m["rows"]:
                names[(r["home"], ids[r["h"]])] += 1
                names[(r["away"], ids[r["a"]])] += 1
                sources.append((mid, r["source_url"], r["source_revision"], r["scraped_at"], r["date"], r["home"], r["away"],
                                f"{r['home_score']}-{r['away_score']}"))
        add("team_names", ((*k, n) for k, n in names.items()))
        add("matches", matches)
        add("match_sources", sources)
        add("players", players)
        add("squads", ((s[0], ids[s[1]], *s[2:]) for s in squads))
        add("scrape_log", {p["url"]: tuple(p.values()) for p in log}.values())
        add("left_out", ((r["reason"], r["date"] or None, r["home"], r["away"], f"{r['home_score']}-{r['away_score']}",
                          r["competition"] or r["competition_text"] or None, r["source_url"]) for r in cleaned["left"]))
        db.commit()
    finally:
        db.close()
    os.replace(temp, path)
    return notes
