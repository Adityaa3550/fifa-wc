"""Phase 1 checks: do the pages agree with each other, and where are the gaps?

Copies of one match are grouped by date and the two teams. Nothing is changed;
the lists written here are the input for cleaning in Phase 2.
"""
from __future__ import annotations

import collections
import csv
import json
import re
import unicodedata
from pathlib import Path

# Only spellings needed to compare pages. The full alias table belongs to Phase 2.
SAME = {"usa": "united states", "cote d'ivoire": "ivory coast", "korea republic": "south korea",
        "czechia": "czech republic", "turkiye": "turkey", "cabo verde": "cape verde",
        "china pr": "china", "congo dr": "dr congo", "democratic republic of the congo": "dr congo",
        "macedonia": "north macedonia", "fyr macedonia": "north macedonia", "swaziland": "eswatini"}


def name_key(name: str | None) -> str:
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().replace("’", "'")
    text = re.sub(r"\s*\(.*?\)|\s*\[.*?\]", "", text).strip()
    return SAME.get(text, text)


def group_matches(rows: list[dict]) -> dict[tuple, list[dict]]:
    groups = collections.defaultdict(list)
    for r in rows:
        if r["date"]:
            groups[(r["date"], *sorted((name_key(r["home"]), name_key(r["away"]))))].append(r)
    return groups


def score_seen(row: dict) -> tuple:
    """The score in alphabetical team order, so home/away order does not matter."""
    pair = [(name_key(row["home"]), int(row["home_score"])), (name_key(row["away"]), int(row["away_score"]))]
    return tuple(s for _, s in sorted(pair))


CONFEDERATIONS = [("UEFA", r"UEFA|European"), ("CONMEBOL", r"Copa América|South American"), ("CAF", r"Africa"),
                  ("AFC", r"AFC|Asian"), ("CONCACAF", r"CONCACAF"), ("OFC", r"OFC|Oceania")]


def team_confederations(rows: list[dict]) -> dict[str, str]:
    """The confederation whose own competitions a team has played in most."""
    seen = collections.defaultdict(collections.Counter)
    for r in rows:
        for label, pattern in CONFEDERATIONS:
            if r["competition"] and re.search(pattern, r["competition"]):
                seen[name_key(r["home"])][label] += 1
                seen[name_key(r["away"])][label] += 1
                break
    return {team: c.most_common(1)[0][0] for team, c in seen.items()}


def unclear_pages(groups: dict[tuple, list[dict]], limit: float = 0.05) -> dict[str, dict]:
    """List pages whose scores often come out reversed against other pages.

    Some lists print the home side's goals first instead of the listed team's,
    without saying who was at home. Their decisive scores cannot be trusted alone.
    """
    compared, reversed_ = collections.Counter(), collections.Counter()
    for group in groups.values():
        for r in group:
            if r["layout"] != "list_own_team_first" or r["home_score"] == r["away_score"]:
                continue
            others = [score_seen(o) for o in group if o["layout"] != "list_own_team_first"]
            if others:
                compared[r["source_url"]] += 1
                reversed_[r["source_url"]] += score_seen(r) not in others and score_seen(r)[::-1] in others
    return {url: {"compared": n, "reversed": reversed_[url]} for url, n in compared.items()
            if reversed_[url] / n > limit}


def coverage(out_dir: Path) -> dict:
    with open(out_dir / "matches_raw.csv", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    # Teams that appear in tournament pages are senior national teams. This
    # leaves out club, youth and select sides found on the team result pages.
    seniors = {name_key(r[s]) for r in rows if r["page_kind"] == "tournament" for s in ("home", "away")}
    senior = [r for r in rows if name_key(r["home"]) in seniors and name_key(r["away"]) in seniors]
    raw_groups = group_matches(senior)
    unclear = unclear_pages(raw_groups)
    groups, only_unclear = {}, 0
    for key, group in raw_groups.items():
        # Rows from unclear pages count only when the match was a draw.
        kept = [r for r in group if r["source_url"] not in unclear or r["home_score"] == r["away_score"]]
        if kept:
            groups[key] = kept
        else:
            only_unclear += 1
    confed = team_confederations(senior)
    checked = {k: g for k, g in groups.items() if len({r["source_url"] for r in g}) > 1}
    disagree = {k: g for k, g in checked.items() if len({score_seen(r) for r in g}) > 1}
    report = {
        "raw_rows": len(rows), "rows_with_non_senior_side": len(rows) - len(senior),
        "senior_rows_without_date": sum(not r["date"] for r in senior),
        "different_matches": len(groups), "seen_on_two_or_more_pages": len(checked),
        "pages_disagree_on_score": len(disagree),
        "pages_with_unclear_score_order": unclear,
        "matches_only_on_unclear_pages": only_unclear,
        "team_appearances_since_1990": dict(collections.Counter(
            confed.get(t, "unknown") for k in groups if k[0] >= "1990" for t in k[1:]).most_common()),
        "first_date": min(k[0] for k in groups), "last_date": max(k[0] for k in groups),
        "matches_by_decade": dict(sorted(collections.Counter(k[0][:3] + "0s" for k in groups).items())),
        "matches_by_year_since_1990": dict(sorted(collections.Counter(k[0][:4] for k in groups if k[0] >= "1990").items())),
        "world_cup_matches": dict(sorted(collections.Counter(
            c for g in groups.values() for c in {r["competition"] for r in g
            if r["competition_kind"] == "world_cup" and r["qualifier"] == "False"}).items())),
        "score_disagreements": [
            {"date": k[0], "teams": k[1:], "versions": sorted({f"{r['home']} {r['home_score']}-{r['away_score']} {r['away']} <{r['source_url']}>" for r in g})}
            for k, g in sorted(disagree.items())],
    }
    (out_dir / "coverage_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report
