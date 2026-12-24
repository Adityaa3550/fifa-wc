"""Pick three Elo settings on 1990-2013 matches. Later matches are never looked at."""
from __future__ import annotations

import itertools
from pathlib import Path

from features.build import by_day, read_matches
from features.elo import Elo, load_config
from data.teams import Teams

FIRST, LAST = "1990-01-01", "2013-12-31"


def error(matches: list[dict], config: dict, teams: Teams) -> float:
    """Mean squared gap between the expected and the actual result (1, 0.5 or 0)."""
    elo, total, n = Elo(config, teams), 0.0, 0
    for day, games in by_day(matches):
        if day >= FIRST:
            for m in games:
                goals = m["home_score"] - m["away_score"]
                total += (elo.expected_home(m) - (0.5 if goals == 0 else goals > 0)) ** 2
                n += 1
        elo.update_day(games)
    return total / n


def search(db: Path) -> list[tuple]:
    matches = [m for m in read_matches(db) if m["usable"] and m["date"] <= LAST]
    base, teams, out = load_config(), Teams(), []
    for k, home, drop in itertools.product((0.4, 0.5, 0.6, 0.7, 0.8, 1.0), (80, 100, 120), (100, 150, 200, 300)):
        out.append((error(matches, {**base, "k_scale": k, "home_advantage": home, "newcomer_drop": drop}, teams), k, home, drop))
    return sorted(out)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    lines = [f"| {e:.5f} | {k} | {h} | {d} |" for e, k, h, d in search(root / "data/football.db")]
    text = "\n".join([f"# Elo settings, compared on matches from {FIRST} to {LAST}", "", "Made by `python -m features.tune`. Lower error is better.",
                      "", "| Error | k_scale | home_advantage | newcomer_drop |", "|---|---|---|---|", *lines]) + "\n"
    (root / "reports/elo_tuning.md").write_text(text, encoding="utf-8")
    print("\n".join(lines[:5]))
