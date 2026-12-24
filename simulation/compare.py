"""Compare the frozen forecast with what happened. The forecast file is only read."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np

from models.dataset import CUTOFF, load, target
from models.metrics import difference, scores
from simulation.engine import ROUNDS
from simulation.freeze import NAME, fingerprint

STAGES = [("Group stage", "2026-06-27"), ("Round of 32", "2026-07-03"), ("Round of 16", "2026-07-07"),
          ("Quarter-finals", "2026-07-11"), ("Semi-finals", "2026-07-15"), ("Third place", "2026-07-18"), ("Final", "2026-07-19")]


def real_matches(db: Path) -> list[dict]:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("""SELECT match_id, date, h.name AS home, a.name AS away, home_score, away_score, home_pens, away_pens,
        extra_time, result_90, host_side FROM matches JOIN teams h ON h.team_id = home_id JOIN teams a ON a.team_id = away_id
        WHERE competition = '2026 FIFA World Cup' AND competition_class = 'world_cup' ORDER BY date, match_id""")]
    con.close()
    for r in rows:
        r["stage"] = next(s for s, last in STAGES if r["date"] <= last)
        gap = r["home_score"] - r["away_score"] or (r["home_pens"] or 0) - (r["away_pens"] or 0)
        r["winner"] = r["home"] if gap > 0 else r["away"] if gap < 0 else None
    return rows


def forecasts(f: dict, rows: list[dict], model: str) -> np.ndarray:
    look = {tuple(p): c for p, c in zip(f["pairings"]["rows"], f["pairings"]["chances"][model])}
    out = []
    for r in rows:
        if r["host_side"] == "away":
            out.append(look[(r["away"], r["home"], "home")][::-1])
        else:
            out.append(look[(r["home"], r["away"], "home" if r["host_side"] == "home" else "neutral")])
    p = np.array(out, float)
    return p / p.sum(1, keepdims=True)


def rounds_reached(rows: list[dict]) -> dict[str, int]:
    """Team -> how many of ROUNDS it reached."""
    reached = {t: 0 for r in rows for t in (r["home"], r["away"])}
    for k, stage in enumerate(["Round of 32", "Round of 16", "Quarter-finals", "Semi-finals", "Final"], 1):
        for r in rows:
            if r["stage"] == stage:
                reached[r["home"]] = reached[r["away"]] = k
    reached[next(r["winner"] for r in rows if r["stage"] == "Final")] = 6
    return reached


def compare(root: Path) -> dict:
    path = root / "forecasts" / NAME
    f, rows = json.loads(path.read_text(encoding="utf-8")), real_matches(root / "data/football.db")
    y = np.array(["HDA".index(r["result_90"]) for r in rows])
    past = load(root / "data/features.csv")
    past = past[past["date"] <= CUTOFF]
    probs = {n: forecasts(f, rows, n) for n in f["pairings"]["chances"]}
    share = np.bincount(target(past), minlength=3) / len(past)
    probs["Class frequencies"] = np.array([share if r["host_side"] != "away" else share[::-1] for r in rows])
    main, dates = f["model"], np.array([r["date"] for r in rows])
    group = np.array([r["stage"] == "Group stage" for r in rows])
    reached = rounds_reached(rows)
    teams, chances = [], {k: ([], []) for k in ROUNDS}
    for t in f["teams"]:
        expected = sum(t[k] for k in ROUNDS)
        teams.append({"team": t["team"], "group": t["group"], "elo": t["elo"], "expected_rounds": expected, "rounds": reached[t["team"]],
                      "finish": ROUNDS[reached[t["team"]] - 1] if reached[t["team"]] else "Group stage",
                      "chance_of_that": t[ROUNDS[reached[t["team"]] - 1]] if reached[t["team"]] else 1 - t["Round of 32"], **{k: t[k] for k in ROUNDS}})
        for i, k in enumerate(ROUNDS, 1):
            chances[k][0].append(t[k])
            chances[k][1].append(reached[t["team"]] >= i)
    matches = [{**{k: r[k] for k in ("match_id", "date", "stage", "home", "away", "home_score", "away_score", "home_pens", "away_pens", "extra_time", "result_90")},
                "chances": probs[main][i].round(4).tolist(), "chance_of_result": float(probs[main][i][y[i]])} for i, r in enumerate(rows)]
    champion = next(t for t in teams if t["rounds"] == 6)
    result = {
        "forecast_file": NAME, "forecast_sha256": fingerprint(path), "forecast_made_at": f["made_at"], "model": main,
        "scores": {n: scores(y, p) for n, p in probs.items()},
        "group_scores": {n: scores(y[group], p[group]) for n, p in probs.items()},
        "knockout_scores": {n: scores(y[~group], p[~group]) for n, p in probs.items()},
        "against_elo": {n: difference(y, p, probs["Elo only"], dates) for n, p in probs.items() if n != "Elo only"},
        "goals": {"favourite_won": int(sum(p.argmax() == k and k != 1 for p, k in zip(probs[main], y))),
                  "draws": int((y == 1).sum()), "expected_draws": float(probs[main][:, 1].sum()),
                  "draws_picked": int((probs[main].argmax(1) == 1).sum())},
        "rounds": {k: {"teams": int(sum(hit)), "forecast_top_teams_right": int(sum(h for _, h in sorted(zip(c, hit), reverse=True)[:sum(hit)])),
                       "brier": float(np.mean((np.array(c) - np.array(hit)) ** 2)), "brier_no_skill": float(np.mean((sum(hit) / 48 - np.array(hit)) ** 2))}
                   for k, (c, hit) in chances.items()},
        "champion": {"team": champion["team"], "chance": champion["Champion"], "rank": 1 + sum(t["Champion"] > champion["Champion"] for t in f["teams"])},
        "teams": teams, "matches": matches}
    (root / "reports/report_card_2026.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    write_report(root, result)
    return result


def score_text(m: dict) -> str:
    text = f"{m['home']} {m['home_score']}-{m['away_score']} {m['away']}"
    if m["home_pens"] is not None:
        return f"{text} ({m['home_pens']}-{m['away_pens']} on penalties)"
    return text + (" after extra time" if m["extra_time"] else "")


def write_report(root: Path, r: dict) -> None:
    order = sorted(r["scores"], key=lambda n: r["scores"][n]["log_loss"])
    part = lambda title, s: ["", f"## {title} ({s[order[0]]['matches']} matches)", "", "| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |", "|---|---|---|---|---|---|---|",
                             *(f"| {n} | {s[n]['log_loss']:.4f} | {s[n]['brier']:.4f} | {s[n]['rps']:.4f} | {s[n]['accuracy']:.1%} | {s[n]['macro_f1']:.3f} | {s[n]['calibration_error']:.3f} |" for n in order)]
    lines = ["# 2026 World Cup report card", "", f"Made by `wc compare` from `{r['forecast_file']}` (made {r['forecast_made_at']}, never changed since).",
             "Forecasts are for the result after 90 minutes, with what was known on 10 June. Nothing was retuned."]
    lines += part("All matches", r["scores"]) + part("Group stage", r["group_scores"]) + part("Knockout stage", r["knockout_scores"])
    lines += ["", "## Against Elo", "", "Difference in log loss with a 95% interval. Below zero is better than Elo.", "", "| Model | Difference | 95% interval |", "|---|---|---|"]
    lines += [f"| {n} | {d[0]:+.4f} | {d[1]:+.4f} to {d[2]:+.4f} |" for n, d in r["against_elo"].items()]
    lines += ["", "## Rounds", "", "How many of the teams rated most likely to reach each round did reach it.", "", "| Round | Places | Right | Brier | Brier with no skill |", "|---|---|---|---|---|"]
    lines += [f"| {k} | {v['teams']} | {v['forecast_top_teams_right']} | {v['brier']:.3f} | {v['brier_no_skill']:.3f} |" for k, v in r["rounds"].items()]
    c, g = r["champion"], r["goals"]
    lines += ["", f"Champion: **{c['team']}**, given {c['chance']:.1%} before the tournament (number {c['rank']} in the forecast).",
              f"Draws after 90 minutes: {g['draws']}, forecast {g['expected_draws']:.1f}. A draw was the single most likely result in {g['draws_picked']} matches."]
    lines += ["", "## Most surprising matches", "", "| Match | Date | Chance given to this 90-minute result |", "|---|---|---|"]
    lines += [f"| {score_text(m)} | {m['date']} | {m['chance_of_result']:.1%} |" for m in sorted(r["matches"], key=lambda m: m["chance_of_result"])[:12]]
    gaps = sorted(r["teams"], key=lambda t: t["rounds"] - t["expected_rounds"])
    row = lambda t: f"| {t['team']} | {t['finish']} | {t['chance_of_that']:.1%} | {t['expected_rounds']:.1f} | {t['rounds']} |"
    head = ["", "| Team | Got to | Chance of getting that far (or of going out in the group) | Rounds expected | Rounds reached |", "|---|---|---|---|---|"]
    lines += ["", "## Teams rated too high", *head, *map(row, gaps[:8]), "", "## Teams rated too low", *head, *map(row, gaps[::-1][:8])]
    (root / "reports/report_card_2026.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
