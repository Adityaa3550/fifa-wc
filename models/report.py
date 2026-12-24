"""Write reports/models.md from the saved results. No number is typed by hand."""
from __future__ import annotations

import json
from pathlib import Path

NAMES = ["Home win", "Draw", "Away win"]


def verdict(name: str, gap: list[float]) -> str:
    mean, low, high = gap
    if high < 0:
        return "better than Elo"
    return "worse than Elo" if low > 0 else "no clear difference from Elo"


def write(root: Path) -> Path:
    r = json.loads((root / "models/saved/results.json").read_text(encoding="utf-8"))
    order = sorted(r["scores"], key=lambda n: r["scores"][n]["log_loss"])
    n = next(iter(r["scores"].values()))["matches"]
    lines = ["# Model report", "", f"Made by `wc train` at {r['made_at']}. The 2026 World Cup is not used anywhere in this report.", "",
             f"- Settings were tuned on 2014 to 2019. The table compares models on {n:,} later matches, from {r['test_period'][0]} to {r['test_period'][1]}.",
             "- Every forecast comes from a model trained only on earlier matches.",
             f"- Chosen: **{r['chosen']}**. Rule: lowest log loss, and among models within 0.001 of it, the best calibration.",
             "- The choice was made on this same period, so the winner's score is slightly flattering. The 2026 World Cup is the clean test.", "",
             "## Comparison", "", "Lower is better except for accuracy and macro F1.", "",
             "| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |", "|---|---|---|---|---|---|---|"]
    for m in order:
        s = r["scores"][m]
        lines.append(f"| {m} | {s['log_loss']:.4f} | {s['brier']:.4f} | {s['rps']:.4f} | {s['accuracy']:.1%} | {s['macro_f1']:.3f} | {s['calibration_error']:.4f} |")
    lines += ["", "## Does it beat Elo?", "", "Difference in log loss from the Elo-only baseline, with a 95% interval (match days resampled 2,000 times).", "",
              "| Model | Difference | 95% interval | Verdict |", "|---|---|---|---|"]
    for m in order:
        if m in r["against_elo"]:
            d = r["against_elo"][m]
            lines.append(f"| {m} | {d[0]:+.4f} | {d[1]:+.4f} to {d[2]:+.4f} | {verdict(m, d)} |")
    lines += ["", "## Log loss by kind of match", "", "| Matches | Count | " + " | ".join(order) + " |", "|---|---|" + "---|" * len(order)]
    lines += [f"| {g} | {v['matches']} | " + " | ".join(f"{v[m]:.4f}" for m in order) + " |" for g, v in r["by_group"].items()]
    lines += ["", f"## Calibration of {r['chosen']}", "", "When it said X%, how often did it happen?", "",
              "| Outcome | Forecasts | Average forecast | Happened |", "|---|---|---|---|"]
    lines += [f"| {NAMES[k]} | {c} | {f:.1%} | {s:.1%} |" for k, _, c, f, s in r["calibration"][r["chosen"]] if c >= 30]
    lines += ["", "## Settings", "", "| Model | Best settings | Tuning log loss | Settings tried |", "|---|---|---|---|"]
    lines += [f"| {m} | {', '.join(f'{k}={v}' for k, v in t[0][1].items()) or 'none'} | {t[0][0]:.4f} | {len(t)} |" for m, t in r["tuning"].items()]
    path = root / "reports/models.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
