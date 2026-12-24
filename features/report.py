"""Feature report: what each column holds, how often it is known, and the confederation check."""
from __future__ import annotations

import collections
from pathlib import Path

from features.build import COLUMNS, IDS, TARGETS, by_day, read_matches
from features.elo import Elo

CUTOFF = "2026-06-10"          # the last day before the 2026 World Cup


def rating_tables(matches: list[dict], tracker_teams, config) -> tuple[list, list, dict]:
    """Ratings at the cutoff, and actual minus expected results between confederations before it."""
    elo, gaps = Elo(config, tracker_teams), collections.defaultdict(list)
    conf, last = tracker_teams.confederation_on, {}
    for day, games in by_day([m for m in matches if m["usable"] and m["date"] <= CUTOFF]):
        for m in games:
            a, b = conf(m["home"], day), conf(m["away"], day)
            last[m["home"]] = last[m["away"]] = day
            if day >= "2006-01-01" and a and b and a != b:
                goals = m["home_score"] - m["away_score"]
                gap = (0.5 if goals == 0 else float(goals > 0)) - elo.expected_home(m)
                gaps[a].append(gap)
                gaps[b].append(-gap)
        elo.update_day(games)
    top = sorted(((t, e) for t, e in elo.ratings.items() if last[t] >= "2024"), key=lambda t: -t[1])
    return top, sorted(((c, len(v), sum(v) / len(v)) for c, v in gaps.items()), key=lambda r: r[2]), elo.ratings


def write(rows: list[dict], db: Path, tracker, out: Path) -> dict:
    matches = read_matches(db)
    top, gaps, ratings = rating_tables(matches, tracker.teams, tracker.config)
    train = [r for r in rows if "1990-01-01" <= r["date"] <= CUTOFF]
    finals = [r for r in rows if r["competition"] == "2026 FIFA World Cup" and r["competition_class"] == "world_cup"]
    field = {r[s] for r in finals for s in ("home", "away")}
    known = lambda group, c: f"{100 * sum(r[c] is not None for r in group) / len(group):.1f}%"
    features = [c for c in COLUMNS if c not in IDS + TARGETS]
    lines = ["# Feature report", "", "Made by `wc features`. Elo settings are in `config/elo.yaml`.", "",
             f"- Rows: {len(rows):,} matches. From 1990 to {CUTOFF}: {len(train):,}. 2026 World Cup: {len(finals)}.", "",
             "## How often each feature is known", "", "| Feature | 1990 to 10 June 2026 | 2026 World Cup |", "|---|---|---|"]
    lines += [f"| {c} | {known(train, c)} | {known(finals, c)} |" for c in features]
    lines += ["", f"## Elo on {CUTOFF}, the day before the World Cup (teams active since 2024)", "", "| Rank | Team | Elo | At the World Cup |", "|---|---|---|---|"]
    lines += [f"| {i} | {t} | {e:.0f} | {'yes' if t in field else 'no'} |" for i, (t, e) in enumerate(top[:30], 1)]
    lines += ["", "## Is a confederation over- or underrated?", "",
              "Actual minus expected result (win 1, draw 0.5) in matches between confederations, 2006 to 10 June 2026.",
              "Below zero means Elo rated that confederation too high.", "", "| Confederation | Matches | Gap per match |", "|---|---|---|"]
    lines += [f"| {c} | {n} | {g:+.3f} |" for c, n, g in gaps]
    # Does the rolling correction, made only from earlier matches, point the right way?
    sides = [r for r in train if r["date"] >= "2006" and not r["same_confederation"] and None not in (r["home_confed_edge"], r["away_confed_edge"])]
    halves = collections.defaultdict(list)
    for r in sides:
        lean = r["home_confed_edge"] - r["away_confed_edge"]
        halves["first side" if lean > 0 else "second side"].append({"H": 1, "D": .5, "A": 0}[r["result_90"]] - r["elo_expected"])
    lines += ["", "The `confed_edge` feature carries this gap over a confederation's previous 200 such matches. When it favoured", "",
              *(f"- the {k}: the first side did {sum(v) / len(v):+.3f} against Elo ({len(v)} matches)" for k, v in sorted(halves.items())),
              "", "Squad caps and ages come from the squad list of that same tournament. Most past matches have none, and stay empty."]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"rows": len(rows), "train_rows": len(train), "world_cup_rows": len(finals), "top10": [(t, round(e)) for t, e in top[:10]],
            "confederation_gap": [(c, n, round(g, 3)) for c, n, g in gaps]}
