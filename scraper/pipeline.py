"""Scrape one tournament: fetch, parse, check, save, and report problems."""
from __future__ import annotations

import csv
import json
import logging
import os
from datetime import timedelta
from pathlib import Path

from .fetch import Fetcher, FetchError, wiki_url
from .parsers.wikipedia import ParseError, parse_matches, parse_squads

log = logging.getLogger("scraper.pipeline")
MATCH_FIELDS = ["match_id", "date", "home", "away", "home_score", "away_score",
                "home_score_90", "away_score_90", "extra_time", "home_pens", "away_pens",
                "competition", "stage", "venue", "neutral",
                "source_url", "source_revision", "scraped_at"]
SQUAD_FIELDS = ["competition", "team", "shirt_number", "position", "player", "date_of_birth",
                "caps", "goals", "club", "source_url", "source_revision", "scraped_at"]


def scrape_tournament(key: str, spec: dict, fetcher: Fetcher, out_dir: Path,
                      max_age: timedelta | None = None) -> dict:
    matches, squads, problems = [], [], []

    for item in spec["match_pages"]:
        url = wiki_url(item["path"])
        try:
            page = fetcher.get(url, max_age)
            for row in parse_matches(page.html, item["stage"]):
                matches.append(_match_row(row, spec, page))
        except (FetchError, ParseError) as exc:
            problems.append(f"{url}: {exc}")

    url = wiki_url(spec["squad_page"])
    try:
        page = fetcher.get(url, max_age)
        squads = [{"competition": spec["competition"], **row, **_source(page)}
                  for row in parse_squads(page.html)]
    except (FetchError, ParseError) as exc:
        problems.append(f"{url}: {exc}")

    problems += check(matches, squads, spec)
    matches.sort(key=lambda r: (r["date"] or "", r["match_id"]))
    _write_csv(out_dir / f"{key}_matches.csv", MATCH_FIELDS, matches)
    _write_csv(out_dir / f"{key}_squads.csv", SQUAD_FIELDS, squads)
    report = {"tournament": key, "matches": len(matches), "players": len(squads),
              "teams": len({r["home"] for r in matches} | {r["away"] for r in matches}),
              "downloads": fetcher.downloads, "problems": problems}
    (out_dir / f"{key}_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                                encoding="utf-8")
    for problem in problems:
        log.error("PROBLEM %s", problem)
    return report


def _source(page) -> dict:
    return {"source_url": page.url, "source_revision": page.revision_id,
            "scraped_at": page.scraped_at}


def _match_row(row: dict, spec: dict, page) -> dict:
    return {**row, "match_id": f"{row['date']}_{row['home']}_{row['away']}".replace(" ", "-"),
            "competition": spec["competition"],
            "neutral": row["home"] not in spec["hosts"] and row["away"] not in spec["hosts"],
            **_source(page)}


def check(matches: list[dict], squads: list[dict], spec: dict) -> list[str]:
    """List everything that looks wrong. Nothing is repaired or filled in here."""
    issues = []
    teams = {r["home"] for r in matches} | {r["away"] for r in matches}
    if len(matches) != spec["expected_matches"]:
        issues.append(f"expected {spec['expected_matches']} matches, got {len(matches)}")
    if len(teams) != spec["expected_teams"]:
        issues.append(f"expected {spec['expected_teams']} teams, got {len(teams)}")
    ids = [r["match_id"] for r in matches]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(f"duplicate match: {duplicate}")
    for r in matches:
        for field in ("date", "home", "away", "home_score", "away_score", "home_score_90", "venue"):
            if r[field] is None:
                issues.append(f"missing {field}: {r['match_id']}")
        if r["home_pens"] is not None and r["home_score"] != r["away_score"]:
            issues.append(f"shoot-out after a decided score: {r['match_id']}")
    squad_teams = {r["team"] for r in squads}
    if squads and squad_teams != teams:
        issues.append(f"squad and match team names differ: {sorted(squad_teams ^ teams, key=str)}")
    for r in squads:
        for field in ("player", "position", "date_of_birth", "caps", "club"):
            if r[field] is None:
                issues.append(f"missing {field}: {r['team']} / {r['player']}")
    return issues


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as handle:  # opens cleanly in Excel
        writer = csv.DictWriter(handle, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)
