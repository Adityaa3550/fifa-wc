"""Phase 2 in one call: raw rows in, football.db and the quality report out."""
from __future__ import annotations

import json
from pathlib import Path

from data.clean import clean_matches, read_rows
from data.official import official_counts, scrape_log
from data.report import load_not_played, write_report
from data.store import write
from data.teams import Teams
from scraper.fetch import cache_paths


def build_database(root: Path, raw: Path | None = None) -> dict:
    interim = root / "data/interim"
    paths = lambda url: cache_paths(raw or root / "data/raw", url)
    index = json.loads((interim / "page_index.json").read_text(encoding="utf-8"))["pages"]
    teams, official = Teams(), official_counts(index, paths)
    cleaned = clean_matches(read_rows(interim / "matches_raw.csv"), teams, official)
    db = root / "data/football.db"
    notes = write(db, teams, cleaned, read_rows(interim / "squads_raw.csv"), scrape_log(index, paths))
    return write_report(db, root / "reports/data_quality.md", cleaned, official,
                        load_not_played(interim / "parse_report.json"), notes)
