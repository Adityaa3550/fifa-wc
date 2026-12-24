"""Parse every saved page into raw row files. Works offline and changes no page.

One match can appear on several pages. All copies are kept here, each with its
own source link; Phase 2 merges them.
"""
from __future__ import annotations

import collections
import faulthandler
import gzip
import hashlib
import inspect
import json
import logging
import os
import re
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

from .fetch import Fetcher, _write_atomic
from .parsers.team_results import CANCELLED, parse_team_results, team_from_title
from .parsers.wikipedia import ParseError, _text, parse_matches, parse_squads, soup_of
from .pipeline import SQUAD_FIELDS, _write_csv

RAW_FIELDS = ["date", "home", "away", "home_score", "away_score", "home_score_90", "away_score_90",
              "extra_time", "home_pens", "away_pens", "competition", "competition_kind", "qualifier",
              "stage", "competition_text", "venue", "location", "neutral", "side_known", "page_kind",
              "layout", "source_url", "source_revision", "scraped_at"]
log = logging.getLogger("scraper.build")
FINALS = {"world_cup", "continental", "intercontinental"}


def read_hosts(html: str) -> list[str]:
    """Host countries from the tournament infobox, or [] when not stated."""
    for th in soup_of(html).select("table.infobox th"):
        if re.match(r"host (country|countries|nation)|^hosts?$", (_text(th) or "").lower()):
            cell = th.find_next_sibling("td")
            return sorted({n for a in (cell.select("a") if cell else []) if (n := _text(a))})
    return []


def _parser_version() -> str:
    """Changes whenever the parsing code changes, so old results are not reused."""
    parsers = sorted((Path(__file__).parent / "parsers").glob("*.py"))
    code = b"".join(f.read_bytes() for f in parsers) + inspect.getsource(parse_page).encode() \
        + inspect.getsource(read_hosts).encode()
    return hashlib.sha256(code).hexdigest()


def parse_page_cached(job: tuple[dict, str, str, str, str]) -> dict:
    """Parse a page, or reuse the saved result if page, settings and code are unchanged."""
    item, html_path, meta_path, store, version = job
    meta = Path(meta_path).read_text(encoding="utf-8")
    key = hashlib.sha256((version + meta + json.dumps(item, sort_keys=True)).encode()).hexdigest()
    saved = Path(store) / f"{Path(meta_path).stem}.json"
    try:
        old = json.loads(saved.read_text(encoding="utf-8"))
        if old["key"] == key:
            return old["result"]
    except (FileNotFoundError, ValueError, KeyError):
        pass
    result = parse_page((item, html_path, meta_path))
    _write_atomic(saved, json.dumps({"key": key, "result": result}, ensure_ascii=False).encode("utf-8"))
    return result


def parse_page(job: tuple[dict, str, str]) -> dict:
    item, html_path, meta_path = job
    meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    html = gzip.decompress(Path(html_path).read_bytes()).decode("utf-8")
    source = {"source_url": meta["url"], "source_revision": meta["revision_id"],
              "scraped_at": meta["scraped_at"], "page_kind": item["kind"]}
    out = {"name": item["name"], "kind": item["kind"], "seed": item["seed"], "depth": item["depth"],
           "matches": [], "squads": [], "not_played": [], "error": None, "hosts": []}
    try:
        if item["kind"] == "squads":
            out["squads"] = [{**r, "competition": (item["seed"] or "").replace("_", " "), **source}
                             for r in parse_squads(html)]
        elif item["kind"] == "team_results":
            rows, skipped = parse_team_results(html, team_from_title(item["name"]))
            out["matches"] = [{**r, "neutral": r.get("neutral_mark"), **source} for r in rows]
            out["not_played"] = skipped
        else:
            if item["depth"] == 0:
                out["hosts"] = read_hosts(html)
            for r in parse_matches(html):
                if r["home_score"] is None or CANCELLED.search(r["score_text"] or ""):
                    out["not_played"].append(f"{r['date']} {r['home']} {r['score_text']} {r['away']}")
                    continue
                out["matches"].append({
                    **r, "competition": item["seed"].replace("_", " "), "layout": "footballbox",
                    "competition_kind": item["competition_kind"], "side_known": True,
                    "qualifier": bool(re.search(r"qualif|preliminary_comp", item["name"], re.I)), **source})
    except ParseError as exc:
        out["error"] = str(exc)
    return out


def _parse_all(jobs: list[tuple], batch: int = 300, attempts: int = 4, worker=parse_page_cached) -> list[dict]:
    """Parse in a few processes, with fresh ones for each batch to release memory.

    If a process dies, the batch is tried again. Pages already parsed were saved,
    so only the unfinished ones are repeated. A batch that keeps failing raises.
    """
    pages = []
    for start in range(0, len(jobs), batch):
        part = jobs[start:start + batch]
        for attempt in range(1, attempts + 1):
            try:
                with ProcessPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2)),
                                         initializer=faulthandler.enable) as pool:
                    pages += list(pool.map(worker, part))
                break
            except BrokenProcessPool:
                log.warning("a parsing process stopped, attempt %d of %d", attempt, attempts)
                if attempt == attempts:
                    raise
        log.info("parsed %d of %d pages", len(pages), len(jobs))
    return pages


def build(raw_dir: Path, out_dir: Path, store: Path | None = None) -> dict:
    index = json.loads((out_dir / "page_index.json").read_text(encoding="utf-8"))
    locate = Fetcher({"min_interval_seconds": 1.0, "user_agent": "offline"}, raw_dir, offline=True)._paths
    store = store or out_dir / "parsed"
    store.mkdir(exist_ok=True)
    version = _parser_version()
    jobs = [(item, *map(str, locate(item["url"])), str(store), version) for item in index["pages"]]
    pages = _parse_all(jobs)

    hosts = {p["seed"].replace("_", " "): p["hosts"] for p in pages if p["hosts"]}
    matches = [m for p in pages for m in p["matches"]]
    for m in matches:
        # Neutral is only decided for final tournaments with a stated host.
        # Everywhere else it stays empty until a source states it.
        if m["page_kind"] == "tournament" and m["competition_kind"] in FINALS and not m["qualifier"]:
            known = hosts.get(m["competition"])
            m["neutral"] = None if not known else m["home"] not in known and m["away"] not in known
    squads = [s for p in pages for s in p["squads"]]
    _write_csv(out_dir / "matches_raw.csv", RAW_FIELDS, matches)
    _write_csv(out_dir / "squads_raw.csv", SQUAD_FIELDS, squads)
    report = {
        "pages": len(pages), "match_rows": len(matches), "squad_rows": len(squads),
        "squad_rows_without_team": sum(not s["team"] for s in squads),
        "rows_by_page_kind": dict(collections.Counter(m["page_kind"] for m in matches)),
        "rows_without_date": sum(m["date"] is None for m in matches),
        "fixtures_without_a_played_score": sum(len(p["not_played"]) for p in pages),
        "pages_without_matches": len([p for p in pages if p["error"]]),
        "download_problems": index["problems"],
    }
    details = {**report, "not_played": {p["name"]: p["not_played"] for p in pages if p["not_played"]},
               "unread_pages": {p["name"]: p["error"] for p in pages if p["error"]},
               "hosts": hosts}
    (out_dir / "parse_report.json").write_text(json.dumps(details, indent=1, ensure_ascii=False), encoding="utf-8")
    return report
