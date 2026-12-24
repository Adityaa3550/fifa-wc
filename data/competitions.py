"""Sort every match into a small set of competition classes."""
from __future__ import annotations

import re

CLASSES = ["world_cup", "world_cup_qualifier", "continental", "continental_qualifier", "nations_league",
           "intercontinental", "other_tournament", "friendly", "unknown"]

WORLD = r"world cup|\bf?w\.? ?c\.? ?(?:q|gs|r|$|-|–|\d)|\bfwcq?\b|\bwcq|\bfifa wc\b"
CONTINENT = (r"european championship|\beuro\b|\be\.?c\.? ?q|\buecq|european nations|asian cup|\bac ?q|copa am[eé]rica|"
             r"south american championship|gold cup|\bcgc\b|concacaf championship|concacaf champ|cccf|africa[n]? (?:cup of )?nations(?! champ)|"
             r"africa cup|afcon|acon|\bcan\b|\ba\.c\.n|oceania (?:cup|nations)|ofc nations|\bonc\b")
QUALIFIER = r"qualif|\bq\b|\bq\.|cq\b|\bqual|q$|\bqr ?\d|prelim"


def classify_label(text: str) -> str:
    """Class for a match known only from team pages, from the words printed there."""
    t = " ".join((text or "").lower().split())
    if not t:
        return "unknown"
    if re.search(r"friendl|exhibition|test match|^match$", t):
        return "friendly"
    qualifier = re.search(QUALIFIER, t)
    if re.search(r"\bchan ?q?\b|african nations champ", t):
        return "other_tournament"
    if re.search(r"nations league|\bunl\b|\bcnl\b|uefa nl", t) and not re.search(CONTINENT + "|" + WORLD, t):
        return "nations_league"
    if re.search(WORLD, t) and not re.search(r"warm|military", t):
        return "world_cup_qualifier" if qualifier else "world_cup"
    if re.search(r"confederations cup|king fahd", t):
        return "intercontinental"
    if re.search(CONTINENT, t) and not re.search(r"saff|eaff|east asian|central asian|south asian|caribbean", t):
        return "continental_qualifier" if qualifier else "continental"
    return "other_tournament"


def classify_page(kind: str, qualifier: bool) -> str:
    """Class for a match found on the tournament's own page."""
    if kind in ("nations_league", "intercontinental"):
        return kind
    return kind + ("_qualifier" if qualifier else "")


def set_aside(text: str, date: str) -> str | None:
    """Why a match is kept out of the senior record, if it is."""
    t = (text or "").lower()
    if "unofficial" in t or "ganefo" in t:
        return "marked unofficial"
    if re.search(r"\bu-?(?:19|20|21|22|23)\b|under-2[0-3]", t):
        return "youth event"
    if re.search(r"olympic", t) and date >= "1992":
        return "under-23 event"
    if re.search(r"(?<!south )(?<!southeast )(?<!east )(?<!west )asian games", t) and date >= "2002":
        return "under-23 event"
    if re.search(r"southeast asian games|\bsea games", t) and date >= "2001":
        return "under-23 event"
    if re.search(r"south asian games", t) and date >= "2004":
        return "under-23 event"
    if re.search(r"all-africa games|african games", t) and date >= "1991":
        return "under-23 event"
    return None
