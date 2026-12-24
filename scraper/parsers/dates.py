"""Read the date formats used on Wikipedia."""
from __future__ import annotations

import re
from datetime import date

MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
MONTHS |= {m[:3]: i for m, i in MONTHS.items()} | {"sept": 9}


def read_date(text: str | None, year: int | None = None) -> str | None:
    """ISO date from the formats used on Wikipedia; None unless day, month and year are known."""
    if not text:
        return None
    if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        parts = int(m[1]), int(m[2]), int(m[3])
    elif m := re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", text):
        if year and int(m[3]) != year:
            return None
        parts = int(m[3]), int(m[2]), int(m[1])  # these pages write the day first
    elif (m := re.search(r"\b(\d{1,2})-([A-Za-z]{3})-(\d{2})\b", text)) and m[2].lower() in MONTHS:
        two = int(m[3])
        parts = two + (2000 if two <= date.today().year % 100 else 1900), MONTHS[m[2].lower()], int(m[1])
    else:
        m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?(?:\s+(\d{4}))?\b", text)
        if m and m[2].lower() in MONTHS:
            day, month, found = m[1], m[2], m[3]
        else:
            m = re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b,?(?:\s+(\d{4}))?", text)
            if not m or m[1].lower() not in MONTHS:
                return None
            month, day, found = m[1], m[2], m[3]
        if not (found or year):
            return None
        parts = int(found or year), MONTHS[month.lower()], int(day)
    try:
        return date(*parts).isoformat()
    except ValueError:
        return None
