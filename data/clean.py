"""Merge the scraped rows into one record per match.

The raw files are only read. Rules, in order:
1. Keep a row when both sides are senior national teams.
2. Copies of a match share the two teams and the date. Copies whose dates differ
   are joined only when no page lists both, so two real matches stay apart.
3. Each page has one vote on the score. The majority wins; on a tie the
   tournament's own page decides. If that does not settle it, the score is left
   empty and the match is marked "disputed".
4. Lists that print goals in an unclear order do not vote on a decisive score.
5. A team page is compared with the opponents' own pages, decade by decade. When
   most of its matches are missing there, that decade of the page is not used.
"""
from __future__ import annotations

import collections
import csv
from datetime import date as Date
from pathlib import Path

from data.competitions import classify_label, classify_page, set_aside
from data.places import Places
from data.teams import Teams
from scraper.coverage import unclear_pages
from scraper.parsers.team_results import team_from_title

KIND_ORDER = ["world_cup", "continental", "intercontinental", "nations_league"]


def read_rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def score_of(r: dict, home: str) -> tuple[int, int]:
    s = (int(r["home_score"]), int(r["away_score"]))
    return s if r["h"] == home else s[::-1]


def voter(r: dict) -> str:
    # A group page and its parent repeat the same box, so a tournament votes once.
    return r["competition"] if r["page_kind"] == "tournament" else r["source_url"]


def prepare(rows: list[dict], teams: Teams) -> tuple[list[dict], list[dict]]:
    """Attach official names. Returns the rows to use and the rows left out, with a reason."""
    used, left = [], []
    for r in rows:
        page = r["source_url"].rsplit("/", 1)[-1]
        r["h"], r["a"] = teams.pair(r["home"], r["away"], r["date"], page)
        r["page_team"] = (teams.resolve(team_from_title(page) or "", r["date"]) if r["page_kind"] == "team_results" else None)
        if not r["h"] or not r["a"]:
            reason = "a side is not a senior national team"
        elif r["h"] == r["a"]:
            reason = "both sides are the same country"
        elif not r["date"]:
            reason = "no date on the page"
        else:
            reason = set_aside(r["competition_text"], r["date"]) if r["page_kind"] == "team_results" else None
        if reason:
            left.append({**r, "reason": reason})
        else:
            used.append(r)
    return used, left


def _apart(a: list[dict], b: list[dict]) -> bool:
    return not ({voter(r) for r in a} & {voter(r) for r in b})


def _same_score(a: list[dict], b: list[dict], unclear: set[str]) -> bool:
    home = a[0]["h"]
    def seen(rows):
        out = set()
        for r in rows:
            s = score_of(r, home)
            out |= {s, s[::-1]} if r["source_url"] in unclear else {s}
        return out
    return bool(seen(a) & seen(b))


def _host_conflict(a: list[dict], b: list[dict]) -> bool:
    def hosts(rows):
        return {r["h"] if r["side"] == "home" else r["a"] if r["side"] == "away" else r["side"] for r in rows if r["side"]}
    x, y = hosts(a), hosts(b)
    return bool(x and y and not x & y)


def _label(rows: list[dict]) -> set[str]:
    return {classify_page(r["competition_kind"], r["qualifier"] == "True") if r["page_kind"] == "tournament"
            else classify_label(r["competition_text"]) for r in rows}


def _same_event(a: list[dict], b: list[dict]) -> bool:
    """Both sides call it the same finals in the same year, so a far-off date is a slip."""
    return (a[0]["date"][:4] == b[0]["date"][:4]
            and bool(_label(a) & _label(b) & {"world_cup", "continental", "intercontinental"}))


def _dates_match(x: str, y: str) -> bool:
    """Close enough to be a slip in one of the pages."""
    if abs((Date.fromisoformat(x) - Date.fromisoformat(y)).days) <= 40:
        return True
    (y1, m1, d1), (y2, m2, d2) = x.split("-"), y.split("-")
    if d1 == d2 and ((y1 == y2) or (m1 == m2 and abs(int(y1) - int(y2)) == 1)):
        return True
    return y1 == y2 and m1 == d2 and d1 == m2


def group_copies(rows: list[dict], unclear: set[str]) -> list[list[dict]]:
    by_pair = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        by_pair[tuple(sorted((r["h"], r["a"])))][r["date"]].append(r)
    out = []
    for dates in by_pair.values():
        groups = [dates[d] for d in sorted(dates)]
        days = [Date.fromisoformat(g[0]["date"]).toordinal() for g in groups]
        near = sorted((days[j] - days[i], i, j) for i in range(len(groups)) for j in range(i + 1, len(groups))
                      if days[j] - days[i] <= 366)
        owner = list(range(len(groups)))
        def find(i):
            while owner[i] != i:
                i = owner[i]
            return i
        for gap, i, j in near:
            a, b = find(i), find(j)
            if a == b or not _apart(groups[a], groups[b]):
                continue
            first, second = dates_of(groups[a])[0], dates_of(groups[b])[0]
            if gap > 1 and (not _same_score(groups[a], groups[b], unclear)
                            or _host_conflict(groups[a], groups[b]) or not (_dates_match(first, second) or _same_event(groups[a], groups[b]))):
                continue
            groups[a] = groups[a] + groups[b]
            groups[b], owner[b] = [], a
        out += [g for g in groups if g]
    return out


def dates_of(rows: list[dict]) -> list[str]:
    """Dates given for a match, best supported first."""
    votes = collections.defaultdict(set)
    for r in rows:
        votes[r["date"]].add(voter(r))
    official = {r["date"] for r in rows if r["page_kind"] == "tournament"}
    return sorted(votes, key=lambda d: (-len(votes[d]), d not in official, d))


def decide_score(rows: list[dict], home: str, unclear: set[str]) -> tuple[tuple[int, int] | None, str]:
    votes = collections.defaultdict(set)
    for r in rows:
        s = score_of(r, home)
        if r["source_url"] in unclear and s[0] != s[1]:
            continue
        votes[s].add(voter(r))
    if not votes:
        return None, "order_unknown"
    if len(votes) == 1:
        score, by = next(iter(votes.items()))
        return score, "agreed" if len(by) > 1 else "single_source"
    ranked = sorted(votes, key=lambda s: -len(votes[s]))
    if len(votes[ranked[0]]) > len(votes[ranked[1]]):
        return ranked[0], "majority"
    top = [s for s in ranked if len(votes[s]) == len(votes[ranked[0]])]
    official = {score_of(r, home) for r in rows if r["page_kind"] == "tournament"} & set(top)
    if len(official) == 1:
        return official.pop(), "tournament_page"
    return None, "disputed"


def _number(text: str) -> int | None:
    return int(text) if text not in ("", None) else None


def merge(rows: list[dict], unclear: set[str]) -> dict:
    """One match from all its copies."""
    rows = sorted(rows, key=lambda r: (r["page_kind"] != "tournament", r["side"] is None, r["side_known"] == "False", r["source_url"]))
    lead = rows[0]
    home, away = lead["h"], lead["a"]
    dates = dates_of(rows)
    score, status = decide_score(rows, home, unclear)
    good = [r for r in rows if score and r["source_url"] not in unclear and score_of(r, home) == score]

    hosts = collections.Counter()
    for r in rows:
        if r["side"]:
            hosts["neutral" if r["side"] == "neutral" else "home" if (r["side"] == "home") == (r["h"] == home) else "away"] += 1
    ranked = hosts.most_common(2)
    side = None
    if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
        side = ranked[0][0]
    elif ranked:
        side = next(("neutral" if r["side"] == "neutral" else "home" if (r["side"] == "home") == (r["h"] == home) else "away")
                    for r in rows if r["side"])

    extra = any(r["extra_time"] == "True" for r in good)
    pens = next(((_number(r["home_pens"]), _number(r["away_pens"]))[::1 if r["h"] == home else -1]
                 for r in good if r["home_pens"] and r["away_pens"]), (None, None))
    s90 = next(((_number(r["home_score_90"]), _number(r["away_score_90"]))[::1 if r["h"] == home else -1]
                for r in good if r["home_score_90"] and r["away_score_90"]
                and (not extra or r["extra_time"] == "True")), (None, None))
    result, basis = None, None
    if score:
        if s90[0] is not None:
            result, basis = s90, "score after 90 minutes"
        elif extra:
            result, basis = (0, 0), "level, because extra time was played"
        else:
            result, basis = score, "no extra time"
            s90 = score
        result = "H" if result[0] > result[1] else "A" if result[0] < result[1] else "D"

    if pens[0] is not None and pens[0] == pens[1]:
        pens = (None, None)                    # a shoot-out cannot end level

    pages = sorted((r for r in rows if r["page_kind"] == "tournament"),
                   key=lambda r: (KIND_ORDER.index(r["competition_kind"]), r["qualifier"] == "True"))
    if pages:
        name, stage = pages[0]["competition"], pages[0]["stage"]
        klass = classify_page(pages[0]["competition_kind"], pages[0]["qualifier"] == "True")
    else:
        labels = collections.Counter(r["competition_text"].strip() for r in rows if r["competition_text"].strip())
        name = max(labels, key=lambda t: (labels[t], len(t))) if labels else None
        classes = collections.Counter(classify_label(t) for t in labels.elements())
        klass, stage = (classes.most_common(1)[0][0] if classes else "unknown"), None
    return {"date": dates[0], "home": home, "away": away,
            "home_score": score and score[0], "away_score": score and score[1],
            "home_score_90": s90[0], "away_score_90": s90[1], "extra_time": int(extra),
            "home_pens": pens[0], "away_pens": pens[1], "result_90": result, "result_90_basis": basis,
            "competition": name, "competition_class": klass, "stage": stage,
            "venue": next((r["venue"] or r["location"] for r in rows if r["venue"] or r["location"]), None),
            "host_side": side or "unknown", "score_status": status, "pages": len({r["source_url"] for r in rows}),
            "other_dates": dates[1:], "rows": rows}


def page_agreement(matches: list[dict]) -> dict[tuple[str, str], tuple[int, int]]:
    """(page, decade) -> (matches that could be confirmed elsewhere, matches that were).

    A match can be confirmed when the opponent's own pages cover that year.
    """
    listed = collections.Counter()
    for m in matches:
        for team in {r["page_team"] for r in m["rows"] if r["page_team"]}:
            listed[(team, m["date"][:4])] += 1
    out = collections.defaultdict(lambda: [0, 0])
    for m in matches:
        for r in {r["source_url"]: r for r in m["rows"] if r["page_team"]}.values():
            other = m["away"] if r["page_team"] == m["home"] else m["home"]
            if listed[(other, r["date"][:4])] < 4:
                continue
            tally = out[(r["source_url"], r["date"][:3] + "0s")]
            tally[0] += 1
            tally[1] += any(o["page_team"] != r["page_team"] for o in m["rows"])
    return {k: tuple(v) for k, v in out.items()}


def untrusted(agreement: dict, least: int = 8, share: float = 0.5) -> set[tuple[str, str]]:
    return {k for k, (n, ok) in agreement.items() if n >= least and ok / n < share}


def mark_clashes(matches: list[dict]) -> None:
    """Flag a one-page match when better supported ones put a side elsewhere that day."""
    by_day = collections.defaultdict(list)
    for m in matches:
        m["flag"] = None
        for team in (m["home"], m["away"]):
            by_day[(m["date"], team)].append(m)
    support = {id(m): len({r["page_team"] or voter(r) for r in m["rows"]}) for m in matches}
    for same_day in by_day.values():
        best = max(support[id(m)] for m in same_day)
        for m in same_day:
            if len(same_day) > 1 and support[id(m)] == 1 and best > 1:
                m["flag"] = "one page only, and a side has a confirmed match the same day"


def check_finals(matches: list[dict]) -> int:
    """The finals pages are complete, so a finals label seen only on team pages is wrong.

    Such World Cup rows are flagged. Continental ones are mostly qualifying ties and are filed there.
    """
    moved = 0
    for m in matches:
        if any(r["page_kind"] == "tournament" for r in m["rows"]):
            continue
        if m["competition_class"] == "world_cup":
            m["flag"] = "called a World Cup finals match, but the World Cup page does not list it"
        elif m["competition_class"] == "continental":
            m["competition_class"] = "continental_qualifier"
            moved += 1
    return moved


def split_qualifiers(matches: list[dict], official: dict[str, int]) -> dict[str, int]:
    """Old tournament pages also list their qualifying rounds. The finals are the last N matches."""
    moved = {}
    groups = collections.defaultdict(list)
    for m in matches:
        if m["competition_class"] == "continental" and any(r["page_kind"] == "tournament" for r in m["rows"]):
            groups[m["competition"]].append(m)
    for name, group in groups.items():
        extra = len(group) - official.get(name, len(group))
        if extra > 0:
            for m in sorted(group, key=lambda m: m["date"])[:extra]:
                m["competition_class"] = "continental_qualifier"
            moved[name] = extra
    return moved


def clean_matches(raw: list[dict], teams: Teams, official: dict[str, int] | None = None) -> dict:
    used, left = prepare(raw, teams)
    places = Places(teams)
    places.learn(used)
    for r in used:
        r["side"] = places.side(r)

    def build(rows):
        copies = collections.defaultdict(list)
        for r in rows:
            copies[(r["date"], *sorted((r["h"], r["a"])))].append(r)
        unclear = set(unclear_pages(copies))
        return [merge(g, unclear) for g in group_copies(rows, unclear)], unclear

    matches, unclear = build(used)
    agreement = page_agreement(matches)
    bad = untrusted(agreement)
    if bad:
        reason = "page disagrees with most other pages in that decade"
        keep = [r for r in used if (r["source_url"], r["date"][:3] + "0s") not in bad]
        left += [{**r, "reason": reason} for r in used if (r["source_url"], r["date"][:3] + "0s") in bad]
        used = keep
        matches, unclear = build(used)
    moved = split_qualifiers(matches, official or {})
    mark_clashes(matches)
    not_finals = check_finals(matches)
    matches.sort(key=lambda m: (m["date"], m["home"], m["away"]))
    return {"matches": matches, "left": left, "unclear": sorted(unclear), "used": len(used),
            "agreement": agreement, "untrusted": sorted(bad), "moved_to_qualifying": moved, "not_finals": not_finals}
