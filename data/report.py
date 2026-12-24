"""Checks on the finished database, and the data quality report. Every number is a query."""
from __future__ import annotations

import collections
import json
import sqlite3
from pathlib import Path

CONFEDERATIONS = ["UEFA", "CAF", "AFC", "CONCACAF", "CONMEBOL", "OFC"]



def checks(db: sqlite3.Connection, official: dict[str, int], not_played: dict[str, list[str]]) -> dict:
    one = lambda q, *a: db.execute(q, a).fetchone()[0]
    rows = lambda q, *a: db.execute(q, a).fetchall()
    pair = "min(home_id, away_id), max(home_id, away_id)"
    out = {
        "same match twice (same teams and day)": one(f"SELECT count(*) FROM (SELECT 1 FROM matches GROUP BY date, {pair} HAVING count(*) > 1)"),
        "negative scores": one("SELECT count(*) FROM matches WHERE min(home_score, away_score, home_score_90, away_score_90) < 0"),
        "score after 90 minutes higher than the final score": one("SELECT count(*) FROM matches WHERE home_score_90 > home_score OR away_score_90 > away_score"),
        "level shoot-outs": one("SELECT count(*) FROM matches WHERE home_pens = away_pens"),
        "matches after the scrape": one("SELECT count(*) FROM matches WHERE date > (SELECT max(substr(scraped_at, 1, 10)) FROM scrape_log)"),
        "missing dates": one("SELECT count(*) FROM matches WHERE date IS NULL OR length(date) <> 10"),
        "matches without a source link": one("SELECT count(*) FROM matches WHERE match_id NOT IN (SELECT match_id FROM match_sources)"),
        "former teams playing after they ended": one("SELECT count(*) FROM matches m JOIN teams t ON t.team_id IN (m.home_id, m.away_id) WHERE t.former AND substr(m.date, 1, 4) + 0 > t.last_year"),
    }
    counts = dict(rows("""SELECT competition, count(DISTINCT m.match_id) FROM matches m
        WHERE competition_class IN ('world_cup', 'continental', 'intercontinental', 'nations_league') AND EXISTS
        (SELECT 1 FROM match_sources s JOIN scrape_log l ON l.url = s.source_url WHERE s.match_id = m.match_id AND l.kind = 'tournament'
         AND s.source_url NOT LIKE '%Nations_League_qualifying')
        GROUP BY 1"""))
    gaps, equal = [], 0
    for name, stated in sorted(official.items()):
        have = counts.get(name, 0)
        if have == stated:
            equal += 1
        else:
            why = [t for page, items in not_played.items() if page.replace("_", " ").startswith(name) for t in items]
            gaps.append({"tournament": name, "stated": stated, "found": have, "not_played_normally": why[:6]})
    clubs = rows("""SELECT date, h.name, a.name, home_score, away_score FROM matches m JOIN teams h ON h.team_id = home_id
        JOIN teams a ON a.team_id = away_id WHERE max(home_score, away_score) >= 20 ORDER BY date""")
    return {"must_be_zero": out, "tournaments_equal": equal, "tournament_gaps": gaps, "very_high_scores": clubs}


def coverage_tables(db: sqlite3.Connection) -> tuple[list, list]:
    by_year = collections.defaultdict(collections.Counter)
    for year, conf, n in db.execute("""SELECT substr(date, 1, 4), t.confederation, count(*) FROM matches m
            JOIN teams t ON t.team_id IN (m.home_id, m.away_id) GROUP BY 1, 2"""):
        by_year[year][conf or "none"] = n
    totals = dict(db.execute("SELECT substr(date, 1, 4), count(*) FROM matches GROUP BY 1"))
    usable = dict(db.execute("SELECT substr(date, 1, 4), sum(usable) FROM matches GROUP BY 1"))
    years = [(y, totals[y], usable[y], *(by_year[y][c] for c in CONFEDERATIONS)) for y in sorted(totals)]
    quality = db.execute("""SELECT t.confederation, count(DISTINCT t.team_id), count(*), round(100.0 * avg(m.pages > 1), 1),
        round(100.0 * avg(m.host_side <> 'unknown'), 1), round(100.0 * avg(m.usable), 1)
        FROM matches m JOIN teams t ON t.team_id IN (m.home_id, m.away_id) WHERE m.date >= '1990' GROUP BY 1 ORDER BY 3 DESC""").fetchall()
    return years, quality


def _table(head: list[str], rows) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join("" if c is None else str(c) for c in r) + " |" for r in rows])


def write_report(db_path: Path, out: Path, cleaned: dict, official: dict, not_played: dict, squad_notes: dict) -> dict:
    db = sqlite3.connect(db_path)
    try:
        result = checks(db, official, not_played)
        years, quality = coverage_tables(db)
        q = lambda s: db.execute(s).fetchall()
        total, usable = q("SELECT count(*), sum(usable) FROM matches")[0]
        first, last = q("SELECT min(date), max(date) FROM matches")[0]
        sizes = {t: q(f"SELECT count(*) FROM {t}")[0][0] for t in ("teams", "matches", "match_sources", "players", "squads", "scrape_log", "left_out")}
        squad = q("""SELECT count(*), round(100.0 * avg(age IS NULL), 1), round(100.0 * avg(caps IS NULL), 1),
                  round(100.0 * avg(goals IS NULL), 1), round(100.0 * avg(club IS NULL), 1) FROM squads""")[0]
        decades = collections.defaultdict(lambda: [0] * 8)
        for y, *n in years:
            for i, v in enumerate(n):
                decades[y[:3] + "0s"][i] += v
        text = f"""# Data quality report

Made by `wc clean`. Every number below is read from `data/football.db`.

- Matches: **{total:,}** from {first} to {last}. Usable for modelling: **{usable:,}**.
- Rows in the database: {", ".join(f"{k} {v:,}" for k, v in sizes.items())}.

## Checks that must be zero

{_table(["Check", "Found"], result["must_be_zero"].items())}

## Where each score comes from

{_table(["Status", "Matches", "Since 1990"], q("SELECT score_status, count(*), sum(date >= '1990') FROM matches GROUP BY 1 ORDER BY 2 DESC"))}

`agreed`: two or more pages give the same score. `single_source`: one page only. `majority` and `tournament_page`:
pages differed and the rule settled it. `disputed` and `order_unknown`: not settled, so the score is empty.
{q("SELECT count(*) FROM matches WHERE flag IS NOT NULL")[0][0]:,} more matches are flagged and not used: the page is contradicted by a better confirmed match that day, or by the World Cup's own page.

## Rows left out

{_table(["Reason", "Rows"], q("SELECT reason, count(*) FROM left_out GROUP BY 1 ORDER BY 2 DESC"))}

Page decades not used because most of their matches are missing from the opponents' pages:
{chr(10).join(f"- {u} ({d})" + f": {cleaned['agreement'][(u, d)][1]} of {cleaned['agreement'][(u, d)][0]} confirmed" for u, d in cleaned["untrusted"]) or "- none"}

Lists that print goals in an unclear order (used only for draws and dates):
{chr(10).join("- " + u for u in cleaned["unclear"]) or "- none"}

## Matches per tournament

{result["tournaments_equal"]} of {len(official)} tournaments have exactly the number of matches their own article states. The others:

{_table(["Tournament", "Stated", "Found", "Listed there but not played normally"], ((g["tournament"], g["stated"], g["found"], "; ".join(g["not_played_normally"])) for g in result["tournament_gaps"]))}

Qualifying matches listed on the same page as the finals were separated for: {", ".join(f"{k} ({v})" for k, v in cleaned["moved_to_qualifying"].items()) or "none"}.
{cleaned["not_finals"]} matches that only team pages call continental finals are not on the finals pages, so they are filed as qualifying.

## Coverage by confederation since 1990

A match between two confederations counts once for each side.

{_table(["Confederation", "Teams", "Appearances", "% on 2+ pages", "% venue side known", "% usable"], quality)}

## Coverage by decade

{_table(["Decade", "Matches", "Usable", *CONFEDERATIONS], ((d, *n) for d, n in sorted(decades.items())))}

## Coverage by year since 1990

{_table(["Year", "Matches", "Usable", *CONFEDERATIONS], (y for y in years if y[0] >= "1990"))}

## Competition classes

{_table(["Class", "Matches", "Since 1990"], q("SELECT competition_class, count(*), sum(date >= '1990') FROM matches GROUP BY 1 ORDER BY 2 DESC"))}

## Squads

{squad[0]:,} entries. Missing: age {squad[1]}%, caps {squad[2]}%, goals {squad[3]}%, club {squad[4]}%. Missing values stay empty.
Fixed while loading: {", ".join(f"{k} ({v})" for k, v in squad_notes.items()) or "nothing"}.

## Very high scores, kept because the pages show them

{_table(["Date", "Home", "Away", "Home goals", "Away goals"], result["very_high_scores"])}
"""
    finally:
        db.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return {"sizes": sizes, "usable": usable, **result}


def load_not_played(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["not_played"]
