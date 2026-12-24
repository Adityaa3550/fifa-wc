"""Match totals that each tournament article states in its own summary box."""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

GAP = r"(?:\s|&nbsp;|&#160;|<[^>]*>)*"


def matches_played(html: str) -> int | None:
    start = html.find("infobox")
    found = re.search(rf"Matches{GAP}played{GAP}(\d+)", html[start:start + 60000]) if start >= 0 else None
    return int(found[1]) if found else None


def official_counts(index: list[dict], paths) -> dict[str, int]:
    """Competition name -> stated number of matches. `paths` maps a URL to its cached files."""
    out = {}
    for page in index:
        if page["kind"] == "tournament" and page["depth"] == 0:
            html = gzip.decompress(paths(page["url"])[0].read_bytes()).decode("utf-8")
            if (n := matches_played(html)) is not None:
                out[page["name"].replace("_", " ")] = n
    return out


def scrape_log(index: list[dict], paths) -> list[dict]:
    out = []
    for page in index:
        meta = json.loads(Path(paths(page["url"])[1]).read_text(encoding="utf-8"))
        out.append({"url": page["url"], "kind": page["kind"], "competition": page["competition"],
                    "revision_id": meta.get("revision_id"), "scraped_at": meta["scraped_at"], "sha256": meta["sha256"]})
    return out
