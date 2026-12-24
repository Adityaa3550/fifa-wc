"""Find the pages to scrape by following a narrow set of links.

Two routes: tournament articles (and their group, knockout and qualifying
sub-pages), and the category of national-team result lists, which is where most
friendlies are. Every page is cached, so an interrupted crawl carries on.
"""
from __future__ import annotations

import json
import logging
import re
from collections import deque
from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote, urlsplit

import lxml.html

from .fetch import Fetcher, FetchError, wiki_url

log = logging.getLogger("scraper.discover")

MATCH_SUFFIX = re.compile(
    r"^_[a-d]$|group|knockout|qualif|round|stage|play-?off|finals|league_[a-d]\b|zone|tournament|repechage|"
    r"uefa|conmebol|concacaf|\bcaf|afc|ofc|inter-?confed", re.I)
SKIP = re.compile(
    r"broadcast|statistic|controvers|_draw|seeding|officials|referee|_bid|mascot|sponsor|ball$|scorers|"
    r"venues|stadium|boycott|awards|women|under-|u-?\d\d|futsal|beach|youth|_v_|_vs?\._|riot|disaster|"
    r"olympic|_final$|ranking|marketing|video_game|album|unofficial|_b_national|template|amateur", re.I)
MAX_DEPTH = 4


def title_of(href: str | None) -> str | None:
    """Article title for a link, or None for anything that is not an article."""
    if not href:
        return None
    parts = urlsplit(href)
    if parts.netloc not in ("", "en.wikipedia.org") or parts.query:
        return None
    path = unquote(parts.path)
    if path.startswith("/wiki/"):
        path = path[len("/wiki/"):]
    elif path.startswith("./"):
        path = path[2:]
    else:
        return None
    return path.replace(" ", "_") or None


def page_name(html: str) -> str | None:
    """The article's own title, so that redirects are recognised as duplicates."""
    match = re.search(r'"wgPageName":("(?:[^"\\]|\\.)*")', html)
    return json.loads(match.group(1)) if match else None


def _hrefs(html: str, xpath: str) -> set[str]:
    return set(lxml.html.fromstring(html.encode("utf-8"), parser=lxml.html.HTMLParser(encoding="utf-8")).xpath(xpath))


def tournament_links(html: str, seed: str) -> tuple[set[str], set[str]]:
    """(match pages, squad pages) that belong to the seed tournament."""
    matches, squads = set(), set()
    for href in _hrefs(html, "//a/@href"):
        title = title_of(href)
        if not title or not title.startswith(seed) or title == seed or ":" in title:
            continue
        rest = title[len(seed):]
        if re.search(r"_squads?$", rest):
            squads.add(title)
        elif MATCH_SUFFIX.search(rest) and not SKIP.search(rest):
            matches.add(title)
    return matches, squads


def _results_title(title: str) -> bool:
    name = title.removeprefix("Category:")
    return bool(re.search(r"national.*(football|soccer).*results", name, re.I)
                and not SKIP.search(name) and not re.search(r"navigational|sidebar", name))


def category_links(html: str) -> set[str]:
    links = _hrefs(html, "//*[@id='mw-subcategories' or @id='mw-pages']//a/@href")
    return {t for href in links if (t := title_of(href)) and _results_title(t)}


def results_links(html: str) -> set[str]:
    return {t for href in _hrefs(html, "//a/@href")
            if (t := title_of(href)) and ":" not in t and _results_title(t)}


def discover(config: dict, fetcher: Fetcher, volatile_age: timedelta | None = None) -> tuple[list[dict], list[str]]:
    """Fetch every relevant page. Returns the page index and a list of problems."""
    queue: deque[dict] = deque()
    for group in config["tournaments"]:
        for seed in group["pages"]:
            queue.append(dict(title=seed, seed=seed, kind="tournament", depth=0,
                              competition=group["competition"], confederation=group["confederation"],
                              competition_kind=group["kind"]))
    queue.append(dict(title=config["results_category"], seed=None, kind="category", depth=0,
                      competition=None, confederation=None, competition_kind=None))
    asked, seen, index, problems = {q["title"] for q in queue}, set(), [], []

    while queue:
        if len(asked) > config["max_pages"]:
            problems.append(f"stopped at the {config['max_pages']}-page limit")
            break
        item = queue.popleft()
        max_age = volatile_age if re.search(r"present|202[6-9]|Category:", item["title"]) else None
        try:
            page = fetcher.get(wiki_url(item["title"]), max_age)
        except FetchError as exc:
            problems.append(str(exc))
            continue
        name = page_name(page.html) or item["title"]
        if name in seen:
            continue
        seen.add(name)
        if item["kind"] == "tournament" and item["depth"] == 0:
            item["seed"] = name  # sub-pages use the article's current title, not a redirect
        if item["kind"] != "category":
            index.append({**item, "name": name, "url": page.url})

        found: list[tuple[str, str]] = []
        if item["kind"] == "category":
            found = [(t, "category" if t.startswith("Category:") else "team_results")
                     for t in category_links(page.html)]
        elif item["kind"] == "tournament" and item["depth"] < MAX_DEPTH:
            matches, squads = tournament_links(page.html, item["seed"])
            found = [(t, "tournament") for t in matches] + [(t, "squads") for t in squads]
        elif item["kind"] == "team_results":
            team = item["title"].split("_national_")[0]  # other periods of the same team
            found = [(t, "team_results") for t in results_links(page.html) if t.startswith(team + "_national_")]
        for title, kind in sorted(found):
            if title not in asked:
                asked.add(title)
                queue.append({**item, "title": title, "kind": kind, "depth": item["depth"] + 1})
        if len(seen) % 50 == 0:
            log.info("progress: %d pages read, %d waiting", len(seen), len(queue))
    return index, problems


def save_index(index: list[dict], problems: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"pages": index, "problems": problems}, indent=1, ensure_ascii=False),
                    encoding="utf-8")
