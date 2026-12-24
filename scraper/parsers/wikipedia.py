"""Turn saved Wikipedia HTML into rows. Anything unreadable stays None."""
from __future__ import annotations

import re

import lxml.etree
import lxml.html
from bs4 import BeautifulSoup

from .dates import read_date

SCORE = re.compile(r"(\d+)\s*[–—―\-−]\s*(\d+)")
MINUTE = re.compile(r"(\d+)(?:\+\d+)?\s*[′'’]")


class ParseError(Exception):
    """The page does not have the structure this parser understands."""


# Parts of a page that never hold match or squad data. Removing them first makes
# parsing several times faster and drops footnote numbers such as "[5]".
NOISE = lxml.etree.XPath(
    "//style | //script | //link | //sup[contains(@class,'reference')] | //span[contains(@class,'flagicon')]"
    " | //*[contains(@class,'navbox') or contains(@class,'reflist') or contains(@class,'mw-references')]"
    " | //*[contains(@class,'mw-editsection')] | //figure | //nav | //header | //footer")


def soup_of(html: str) -> BeautifulSoup:
    root = lxml.html.document_fromstring(html.encode("utf-8"), parser=lxml.html.HTMLParser(encoding="utf-8"))
    for node in NOISE(root):
        if node.getparent() is not None:
            node.drop_tree()  # keeps any text that follows the removed element
    for node in root.iter(lxml.etree.Element):
        for name in ("data-mw", "about", "typeof", "style", "srcset", "rel"):
            node.attrib.pop(name, None)
    return BeautifulSoup(lxml.html.tostring(root, encoding="unicode"), "lxml")


def _text(node) -> str | None:
    if node is None:
        return None
    text = re.sub(r"\s+", " ", node.get_text(" ", strip=True).replace("\xa0", " ")).strip()
    return re.sub(r" (?=[,)])|(?<=\() ", "", text) or None


def _score(text: str | None) -> tuple[int | None, int | None]:
    match = SCORE.search(text or "")
    return (int(match[1]), int(match[2])) if match else (None, None)


def _team(cell) -> str | None:
    if cell is None:
        return None
    links = [a for a in cell.select("a") if a.get_text(strip=True)]
    return _text(links[0]) if links else _text(cell)


def _goals_by_90(cell) -> tuple[int, int]:
    """Goals listed in a cell: (all of them, those scored by the 90th minute)."""
    minutes = [int(m) for m in MINUTE.findall(cell.get_text(" ") if cell else "")]
    return len(minutes), sum(m <= 90 for m in minutes)


def parse_matches(html: str, stage: str | None = None) -> list[dict]:
    boxes = soup_of(html).select("div.footballbox")
    if not boxes:
        raise ParseError("no match boxes found")
    return [parse_box(box, stage) for box in boxes]


def parse_box(box, stage: str | None, year: int | None = None) -> dict:
    if stage is None:
        heading = box.find_previous("h2")
        stage = _text(heading)
    score_text = _text(box.select_one(".fscore"))
    home_score, away_score = _score(score_text)
    extra_time = bool(re.search(r"a\.?\s*e\.?\s*t|g\.?g\.?", score_text or "", re.I))

    pens = (None, None)
    for header in box.select("th"):
        if (_text(header) or "").lower().startswith("penalt"):
            row = header.find_parent("tr").find_next_sibling("tr")
            pens = _score(_text(row.find("th")) if row else None)

    # Score after 90 minutes. For extra-time games it is rebuilt from the goal
    # minutes, and only trusted if those goals add up to the final score.
    home_90, away_90 = home_score, away_score
    if extra_time:
        goal_row = box.select_one("tr.fgoals")
        home_all, home_90 = _goals_by_90(goal_row and goal_row.select_one(".fhgoal"))
        away_all, away_90 = _goals_by_90(goal_row and goal_row.select_one(".fagoal"))
        if (home_all, away_all) != (home_score, away_score) or home_90 != away_90:
            home_90 = away_90 = None

    return {
        "date": read_date(_text(box.select_one(".fdate .bday")) or _text(box.select_one(".fdate")), year),
        "stage": stage,
        "home": _team(box.select_one(".fhome")),
        "away": _team(box.select_one(".faway")),
        "home_score": home_score, "away_score": away_score,
        "home_score_90": home_90, "away_score_90": away_90,
        "extra_time": extra_time,
        "home_pens": pens[0], "away_pens": pens[1],
        "score_text": score_text,
        "venue": _text(box.select_one('[itemprop="location"] [itemprop~="name"]')),
    }


def parse_standings(html: str) -> dict[str, dict]:
    """Read the group table, used only to double-check the scraped matches."""
    for table in soup_of(html).select("table.wikitable"):
        heads = [(_text(th) or "") for th in table.find("tr").find_all("th")]
        if {"Pld", "GF", "GA"} <= set(heads):
            result = {}
            for row in table.find_all("tr")[1:]:
                cells = row.find_all(["th", "td"])
                if len(cells) < heads.index("GA") + 1:
                    continue
                name = _team(cells[1])
                result[name] = {k: int(_text(cells[heads.index(k)]))
                                for k in ("Pld", "W", "D", "L", "GF", "GA")}
            return result
    raise ParseError("no group table found")


def parse_squads(html: str) -> list[dict]:
    rows = []
    for table in soup_of(html).select("table"):
        players = table.select("tr.nat-fs-player")
        if not players:
            continue
        heads = [(_text(th) or "").lower() for th in table.find("tr").find_all("th")]
        heading = table.find_previous(["h2", "h3", "h4"])  # older pages use h2
        for player in players:
            cells = player.find_all(["th", "td"], recursive=False)
            col = dict(zip(heads, cells))
            position = re.search(r"GK|DF|MF|FW", _text(col.get("pos.")) or "")
            name = re.sub(r"\s*\(\s*(?:(?:vice-)?captain|c)\s*\)", "", _text(col.get("player")) or "", flags=re.I)
            rows.append({
                "team": _text(heading),
                "shirt_number": _int(col.get("no.")),
                "position": position.group(0) if position else None,
                "player": re.sub(r"\s*\[.*?\]", "", name).strip() or None,
                "date_of_birth": _text(player.select_one(".bday")),
                "caps": _int(col.get("caps")),
                "goals": _int(col.get("goals")),
                "club": _text(col.get("club")),
            })
    if not rows:
        raise ParseError("no squad tables found")
    return rows


def _int(cell) -> int | None:
    match = re.match(r"\d+", _text(cell) or "")
    return int(match.group(0)) if match else None
