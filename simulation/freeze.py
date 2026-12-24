"""Make the 10 June 2026 forecast once, and never overwrite it.

Nothing here reads a 2026 World Cup result. The file stores the forecast, the
probabilities of three models for every possible pairing, and fingerprints of
the model and code inputs, so a later comparison can show nothing was changed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib

from models.dataset import CUTOFF
from simulation.engine import FORMAT, ROUNDS, load_format, simulate
from simulation.strength import Strength, describe_pairs, overtime_settings, tracker_until

HOSTS = ("Mexico", "Canada", "United States")
NAME = f"wc2026_frozen_{CUTOFF}.json"


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(root: Path, which: str = "frozen", last_day: str = CUTOFF) -> tuple[dict, dict, Strength, object]:
    bundle = joblib.load(root / f"models/saved/{which}.joblib")
    if which == "frozen" and bundle["trained_to"] > CUTOFF:
        raise ValueError(f"the frozen model has seen matches up to {bundle['trained_to']}")
    fmt, tracker = load_format(), tracker_until(root / "data/football.db", last_day)
    teams = [t for g in fmt["groups"].values() for t in g]
    strength = Strength(bundle, tracker, teams, overtime_settings(root, bundle), "2026-06-11", fmt["competition"], hosts=HOSTS)
    return bundle, fmt, strength, tracker


def freeze(root: Path, runs: int = 50000, seed: int = 2026) -> Path:
    out = root / "forecasts" / NAME
    if out.exists():
        raise FileExistsError(f"{out.name} already exists. A frozen forecast is made once.")
    bundle, fmt, strength, tracker = prepare(root)
    result = simulate(fmt, strength, runs, seed)
    pairs = [(a, b, "home" if h else "neutral") for a, b, h in strength.rows]
    frame = describe_pairs(tracker, pairs, "2026-06-11", fmt["competition"], "world_cup")
    models = {n: m.predict(frame).round(5).tolist() for n, m in bundle["models"].items()}
    forecast = {
        "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "knowledge_until": tracker.today,
        "model": bundle["chosen"], "trained_to": bundle["trained_to"], "training_matches": bundle["matches"],
        "note": "Made after the tournament, from data up to knowledge_until only. No 2026 World Cup result was used.",
        "fingerprints": {"model": fingerprint(root / "models/saved/frozen.joblib"), "format": fingerprint(FORMAT),
                         "features": fingerprint(root / "data/features.csv")},
        "overtime": strength.overtime, **result,
        "group_matches": [{**m, "chances": [round(float(v), 4) for v in strength.result(m["home"], m["away"], m["country"])]}
                          for m in fmt["group_matches"]],
        "pairings": {"columns": ["first", "second", "venue"], "rows": pairs, "chances": models}}
    out.parent.mkdir(exist_ok=True)
    temp = out.with_suffix(".tmp")
    temp.write_text(json.dumps(forecast, indent=1, ensure_ascii=False), encoding="utf-8")
    temp.rename(out)
    write_report(root, forecast)
    return out


def write_report(root: Path, f: dict) -> None:
    pct = lambda v: "<0.1%" if 0 < v < 0.001 else f"{v:.1%}"
    o = f["overtime"]
    lines = ["# 2026 World Cup forecast, frozen at 10 June 2026", "",
             f"Made by `wc freeze` with {f['runs']:,} simulated tournaments. Model: {f['model']}, trained on {f['training_matches']:,} matches up to {f['trained_to']}.", "",
             f"**This was made after the tournament, on {f['made_at'][:10]}, using only data up to {f['knowledge_until']}.** No 2026 World Cup result was used. The comparison is in `report_card_2026.md`.", "",
             "## Chance of reaching each round", "", "| Team | Group | " + " | ".join(ROUNDS) + " |", "|---|---|" + "---|" * len(ROUNDS)]
    lines += [f"| {t['team']} | {t['group']} | " + " | ".join(pct(t[r]) for r in ROUNDS) + " |" for t in f["teams"]]
    lines += ["", "## Groups", "", "| Group | Team | 1st | 2nd | 3rd | 4th | Through as a third |", "|---|---|---|---|---|---|---|"]
    for t in sorted(f["teams"], key=lambda t: (t["group"], -t["group_1"])):
        lines.append(f"| {t['group']} | {t['team']} | " + " | ".join(pct(t[f"group_{p}"]) for p in (1, 2, 3, 4)) + f" | {pct(t['third_and_through'])} |")
    lines += ["", "## Assumptions", "",
              "- Team strength is what was known on 10 June and does not change during a simulated tournament. Real strength is uncertain, so the favourites' chances are probably a little too high.",
              f"- Extra time is played at {o['extra_time_share']:.0%} of the expected 90-minute goals, measured on {o['extra_time_matches']} real matches before the cutoff.",
              f"- Shoot-outs lean slightly to the higher-rated side, which won {o['favourite_shootout_wins']:.0%} of {o['shootouts']} real ones.",
              "- Mexico, Canada and the United States get home advantage only in matches in their own country.",
              "- Yellow and red cards are not simulated. Teams still level after goals are separated by the June 2026 FIFA ranking.",
              "- Rest days are treated as equal for both sides.",
              "- The saved pages do not number the knockout venues, so the played bracket was used to tell which venue belongs to which match number. That schedule was public before the tournament."]
    (root / "reports/forecast_2026.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
