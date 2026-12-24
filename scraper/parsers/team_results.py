"""Parse the per-team result lists, where most friendlies are found.

Two layouts are understood: collapsible match boxes, and plain list tables.
Rows that cannot be read are returned separately so they can be reported.
"""
from __future__ import annotations

import re

from .dates import read_date
from .wikipedia import MINUTE, ParseError, parse_box, _score, _text, soup_of

AET = re.compile(r"a\.?\s?e\.?\s?t|asdet|g\.?\s?g\.?\b|after extra", re.I)
PENS = re.compile(r"(\d+)\s*[–—\-−:]\s*(\d+)\s*(?:p\b|pen|pso)|(?:p\b|pen\w*|pso)\.?\s*:?\s*(\d+)\s*[–—\-−:]\s*(\d+)", re.I)
CANCELLED = re.compile(r"cancel|postpone|abandon|annul|void|w/?o\b|walkover|awarded|not played|suspend", re.I)
HEADERS = {
    "date": ("date",), "opponent": ("opponent", "opponents", "opposition", "against", "versus"),
    "home": ("home team", "home", "team 1", "team1"), "away": ("away team", "away", "team 2", "team2"),
    "score": ("score", "result", "final score", "results", "scores", "f–a", "res."),
    "venue": ("venue", "location", "city", "stadium", "place", "ground", "host city", "site"),
    "competition": ("competition", "tournament", "type", "match type", "event", "status", "round", "occasion"),
}


def team_from_title(title: str) -> str | None:
    match = re.match(r"(.+?)_(?:men's_)?national_(?:association_)?(?:football|soccer)", title)
    return match.group(1).replace("_", " ") if match else None


def _heading_year(node) -> int | None:
    heading = node.find_previous(["h2", "h3", "h4", "caption"])
    for _ in range(3):
        if heading is None:
            return None
        if m := re.fullmatch(r"\D*(\d{4})\D*", _text(heading) or ""):
            return int(m[1])
        heading = heading.find_previous(["h2", "h3", "h4"])
    return None


def _detail(text: str) -> tuple[bool, tuple[int | None, int | None]]:
    match = PENS.search(text)
    pens = tuple(int(g) for g in match.groups() if g is not None) if match else (None, None)
    return bool(AET.search(text)), pens


def _row(**values) -> dict:
    base = dict.fromkeys(["date", "home", "away", "home_score", "away_score", "home_score_90",
                          "away_score_90", "extra_time", "home_pens", "away_pens",
                          "competition_text", "venue", "location", "layout"])
    return {**base, **values}


def parse_team_results(html: str, page_team: str | None) -> tuple[list[dict], list[str]]:
    soup = soup_of(html)
    rows, skipped = [], []
    for box in soup.select("table.tmpl-football-box-collapsible"):
        _collapsible(box, rows, skipped)
    for box in soup.select("div.footballbox"):
        row = parse_box(box, "", _heading_year(box))
        if row["home_score"] is None or CANCELLED.search(row["score_text"] or ""):
            skipped.append(f"no played score: {row['date']} {row['home']} {row['score_text']} {row['away']}")
            continue
        small = box.select_one(".frnd, .fleft small")
        rows.append(_row(**{k: v for k, v in row.items() if k not in ("stage", "score_text")},
                         competition_text=_text(small), location=row["venue"],
                         layout="footballbox"))
    for table in soup.select("table.wikitable"):
        _list_table(table, page_team, rows, skipped)
    if not rows and not skipped:
        raise ParseError("no match lists found")
    return rows, skipped


def _collapsible(box, rows, skipped) -> None:
    trs = box.find_all("tr")
    cells = trs[0].find_all("td", recursive=False)
    if len(cells) < 5:
        skipped.append(f"unexpected match box: {_text(trs[0])}")
        return
    date_cell, home, score, away, place = cells[:5]
    score_text = _text(score) or ""
    home_score, away_score = _score(score_text)
    if home_score is None or CANCELLED.search(score_text):
        skipped.append(f"no played score: {_text(trs[0])}")
        return
    extra, pens = _detail(score_text)
    first = date_cell.find("span")
    when = read_date(_text(first), _heading_year(box)) or read_date(_text(date_cell), _heading_year(box))
    h90, a90 = home_score, away_score
    if extra:
        detail = trs[1].find_all("td", recursive=False) if len(trs) > 1 else []
        h90 = a90 = None
        if len(detail) >= 4:
            mins = [[int(m) for g in cell.select(".fb-goal") for m in MINUTE.findall(g.get_text(" "))]
                    for cell in (detail[1], detail[3])]
            by90 = [sum(m <= 90 for m in side) for side in mins]
            if [len(s) for s in mins] == [home_score, away_score] and by90[0] == by90[1]:
                h90, a90 = by90
    rows.append(_row(
        date=when, home=_text(home), away=_text(away), home_score=home_score, away_score=away_score,
        home_score_90=h90, away_score_90=a90, extra_time=extra, home_pens=pens[0], away_pens=pens[1],
        competition_text=_text(date_cell.find("small")), venue=_text(box.select_one(".location")),
        location=_text(place), layout="collapsible"))


def _grid(table) -> list[list]:
    """Rows of cells with rowspan and colspan expanded."""
    grid, carry = [], {}
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue  # belongs to a table nested inside a cell
        row, col = [], 0
        cells = iter(tr.find_all(["td", "th"], recursive=False))
        cell = next(cells, None)
        while cell is not None or col in carry:
            if col in carry:
                node, left = carry.pop(col)
                row.append(node)
                if left > 1:
                    carry[col] = (node, left - 1)
                col += 1
                continue
            span = _span(cell, "rowspan")
            for _ in range(_span(cell, "colspan")):
                row.append(cell)
                if span > 1:
                    carry[col] = (cell, span - 1)
                col += 1
            cell = next(cells, None)
        grid.append(row)
    return grid


def _span(cell, name) -> int:
    value = re.match(r"\d+", cell.get(name, "1"))
    return max(1, min(int(value[0]), 500)) if value else 1


def _columns(row) -> dict[str, int]:
    names = [re.sub(r"\s*\[.*?\]|\*", "", (_text(c) or "")).lower().strip() for c in row]
    found = {}
    for key, options in HEADERS.items():
        for option in options:
            if option in names:
                found[key] = names.index(option)
                break
    return found


def _list_table(table, page_team, rows, skipped) -> None:
    grid = _grid(table)
    header_at, cols = next(((i, c) for i, r in enumerate(grid[:3])
                            if (c := _columns(r)) and {"date", "score"} <= set(c)
                            and ("opponent" in c or {"home", "away"} <= set(c))), (None, {}))
    if header_at is None:
        return
    year = _heading_year(table)
    for cells in grid[header_at + 1:]:
        if len(set(map(id, cells))) == 1:  # a full-width year row
            if m := re.fullmatch(r"\D*(\d{4})\D*", _text(cells[0]) or ""):
                year = int(m[1])
            continue
        if len(cells) <= max(cols[k] for k in ("date", "score")) or _columns(cells).keys() >= {"date", "score"}:
            continue
        get = lambda key: cells[cols[key]] if key in cols and cols[key] < len(cells) else None
        score_text = _text(get("score")) or ""
        label = " | ".join(filter(None, (_text(get(k)) for k in ("date", "home", "away", "opponent", "score"))))
        first, second = _score(score_text.replace(":", "–"))
        if first is None or CANCELLED.search(score_text):
            skipped.append(f"no played score: {label}")
            continue
        extra, pens = _detail(score_text)
        values = dict(date=read_date(_text(get("date")), year), competition_text=_text(get("competition")),
                      venue=_text(get("venue")), location=_text(get("venue")), extra_time=extra,
                      home_score=first, away_score=second,
                      home_score_90=None if extra else first, away_score_90=None if extra else second,
                      home_pens=pens[0], away_pens=pens[1])
        if "opponent" in cols:
            if not page_team:
                skipped.append(f"page team unknown: {label}")
                continue
            # The page lists its own team's goals first. Which side was "home" is
            # only known when the table says so with an H / A / N mark.
            place = " ".join(filter(None, (_text(get("venue")), _text(get("opponent")))))
            mark = re.search(r"\((H|A|N)\)", place)
            values.update(home=page_team, away=_text(get("opponent")), layout="list_own_team_first")
            if mark and mark[1] == "A":
                values = _swap(values)
            values["side_known"] = bool(mark)
            values["neutral_mark"] = mark[1] == "N" if mark else None
        else:
            values.update(home=_text(get("home")), away=_text(get("away")), layout="list_home_away")
        rows.append(_row(**values))


def _swap(v: dict) -> dict:
    out = dict(v)
    for a, b in (("home", "away"), ("home_score", "away_score"), ("home_score_90", "away_score_90"),
                 ("home_pens", "away_pens")):
        out[a], out[b] = v[b], v[a]
    return out
