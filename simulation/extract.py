"""Read the format of the 2026 World Cup from the saved pages into config/worldcup2026.json.

Groups, rankings, dates, venues, bracket and the third-place table are copied.
The pages were saved after the tournament, so they also show results. Scores are
not copied. Final group positions are used once, to tell which match number each
knockout venue belongs to, because the pages name the teams and not the number.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from data.teams import Teams
from scraper.fetch import cache_paths, wiki_url

GROUPS = "ABCDEFGHIJKL"
CITIES = {"Mexico": ["Mexico City", "Zapopan", "Guadalupe"], "Canada": ["Toronto", "Vancouver"]}
# Which earlier winners meet, by FIFA match number (checked below against the bracket that was played).
LATER = {89: (74, 77), 90: (73, 75), 91: (76, 78), 92: (79, 80), 93: (83, 84), 94: (81, 82), 95: (86, 88), 96: (85, 87),
         97: (89, 90), 98: (93, 94), 99: (91, 92), 100: (95, 96), 101: (97, 98), 102: (99, 100), 104: (101, 102)}


def _text(node) -> str:
    return re.sub(r"\s*\[.*?\]", "", node.get_text(" ", strip=True)).strip()


def _boxes(soup) -> list[dict]:
    out = []
    for box in soup.select(".footballbox"):
        place = [p.strip() for p in _text(box.select_one(".fright")).split("Attendance")[0].split(",")]
        out.append({"date": box.select_one(".bday").get_text(), "home": _text(box.select_one(".fhome")),
                    "away": _text(box.select_one(".faway")), "venue": place[0], "city": place[1]})
    return out


def extract(root: Path) -> dict:
    page = lambda t: BeautifulSoup(gzip.decompress(cache_paths(root / "data/raw", wiki_url(t))[0].read_bytes()), "lxml")
    teams = Teams()
    name = lambda t: teams.resolve(re.sub(r"\s*\(H\)$", "", t), "2026-06-11")
    country = lambda city: next((c for c, cities in CITIES.items() if city in cities), "United States")
    groups, ranking, fixtures, slot_of = {}, {}, [], {}
    for g in GROUPS:
        soup = page(f"2026_FIFA_World_Cup_Group_{g}")
        listing, standing = soup.select("table.wikitable")[:2]
        rows = [[_text(c) for c in r.select("th,td")] for r in listing.select("tr")[2:6]]
        groups[g] = [name(r[1]) for r in rows]
        ranking.update({name(r[1]): int(r[-1]) for r in rows})
        for r in standing.select("tr")[1:5]:
            cells = [_text(c) for c in r.select("th,td")]
            slot_of[name(cells[1])] = f"{cells[0]}{g}"
        for b in _boxes(soup):
            fixtures.append({"group": g, "date": b["date"], "home": name(b["home"]), "away": name(b["away"]),
                             "venue": b["venue"], "city": b["city"], "country": country(b["city"])})
    knockout = page("2026_FIFA_World_Cup_knockout_stage")
    schedule = {}
    for item in knockout.select("li"):
        if m := re.match(r"Match (\d+)\s*: (Winner|Runner-up) Group (\w) vs (Winner|Runner-up|Third-place) Group ([A-L/]+)$", _text(item)):
            side = lambda kind, g: {"Winner": "1", "Runner-up": "2", "Third-place": "3"}[kind] + g.replace("/", "")
            schedule[int(m[1])] = [side(m[2], m[3]), side(m[4], m[5])]
    table = {}
    combos = next(t for t in knockout.select("table") if t.caption and "Combinations" in t.caption.get_text()).select("tr")
    hosts = [c.split()[0] for c in (_text(x) for x in combos[0].select("th,td")) if c.endswith("vs")]
    for r in combos[1:]:
        cells = [_text(c) for c in r.select("th,td")]
        picked = [c for c in cells[1:] if re.fullmatch(r"3[A-L]", c)]
        table["".join(c for c in cells[1:13] if c)] = {h: p[1] for h, p in zip(hosts, picked)}

    # Venues: walk the played bracket and give each box its match number.
    fits = lambda want, have: have[0] == want[0] and have[1] in want[1:]
    number, played = {}, {}
    boxes = [{**b, "teams": {name(b["home"]), name(b["away"])}} for b in _boxes(knockout)]
    boxes = [b for b in boxes if None not in b["teams"]]
    for b in boxes[:16]:
        slots = [slot_of[t] for t in b["teams"]]
        found = [n for n, (x, y) in schedule.items() if (fits(x, slots[0]) and fits(y, slots[1])) or (fits(x, slots[1]) and fits(y, slots[0]))]
        assert len(found) == 1, (b, found)
        number[found[0]] = b
        played[found[0]] = b["teams"]
    for n, (x, y) in LATER.items():
        found = [b for b in boxes[16:] if b["teams"] & played[x] and b["teams"] & played[y] and (n != 104 or b is boxes[-1])]
        found = found[-1:] if n == 104 else found[:1]
        assert found, f"no box for match {n}"
        number[n], played[n] = found[0], found[0]["teams"]
    bracket = [{"match": n, "date": number[n]["date"], "venue": number[n]["venue"], "city": number[n]["city"],
                "country": country(number[n]["city"]), "sides": schedule.get(n) or [f"W{i}" for i in LATER[n]]}
               for n in sorted([*schedule, *LATER])]
    out = {"competition": "2026 FIFA World Cup", "source": [wiki_url("2026_FIFA_World_Cup_knockout_stage"), wiki_url("2026_FIFA_World_Cup_Group_A")],
           "groups": groups, "fifa_ranking_june_2026": ranking, "group_matches": sorted(fixtures, key=lambda f: (f["date"], f["group"])),
           "knockout": bracket, "third_place_table": table}
    check(out)
    return out


def check(f: dict) -> None:
    """Refuse a format that does not add up."""
    assert sorted(len(v) for v in f["groups"].values()) == [4] * 12 and len({t for v in f["groups"].values() for t in v}) == 48
    assert None not in f["fifa_ranking_june_2026"] and len(set(f["fifa_ranking_june_2026"].values())) == 48
    assert len(f["group_matches"]) == 72 and len(f["knockout"]) == 31 and len(f["third_place_table"]) == 495
    third = {m["sides"][0]: m["sides"][1][1:] for m in f["knockout"] if m["sides"][1][0] == "3"}
    for groups, row in f["third_place_table"].items():
        assert len(groups) == 8 and sorted(row.values()) == sorted(groups) and set(row) == set(third)
        assert all(g in third[w] for w, g in row.items()), (groups, row)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    (root / "config/worldcup2026.json").write_text(json.dumps(extract(root), indent=1, ensure_ascii=False), encoding="utf-8")
