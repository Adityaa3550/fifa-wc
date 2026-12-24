"""Tune on 2014-2019, compare on 2020 to 10 June 2026, then freeze.

Every forecast comes from a model trained only on earlier matches. The 2026
World Cup is not opened here: its matches are removed as soon as they are read.
"""
from __future__ import annotations

import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from models import zoo
from models.dataset import CUTOFF, load, target
from models.metrics import calibration_table, difference, log_losses, scores

TUNE = [("2014-01-01", "2015-12-31"), ("2016-01-01", "2017-12-31"), ("2018-01-01", "2019-12-31")]
TEST = [("2020-01-01", "2021-12-31"), ("2022-01-01", "2022-12-31"), ("2023-01-01", "2023-12-31"),
        ("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2026-01-01", CUTOFF)]
GRIDS = {
    "Class frequencies": (zoo.Frequencies, {}),
    "Elo only": (zoo.EloOnly, {"C": [1.0], "half_life": [None, 16, 8]}),
    "Logistic regression": (zoo.Logistic, {"C": [0.003, 0.03, 0.3], "half_life": [None, 16, 8]}),
    "Random Forest": (zoo.Forest, {"min_samples_leaf": [25, 50, 100], "max_features": [0.2, 0.4], "half_life": [None]}),
    "Gradient boosting": (zoo.Boosting, {"learning_rate": [0.05], "max_iter": [80, 150, 250], "max_leaf_nodes": [4, 8],
                                         "min_samples_leaf": [100], "l2_regularization": [10.0], "half_life": [None, 16]}),
    "Poisson / Dixon-Coles": (zoo.Goals, {"alpha": [1e-4, 1e-2, 1e-1], "half_life": [None, 16, 8]}),
}
BASELINES = ("Class frequencies", "Elo only")


def options(grid: dict) -> list[dict]:
    return [dict(zip(grid, values)) for values in itertools.product(*grid.values())]


def forecast(df: pd.DataFrame, make, settings: dict, periods) -> tuple[np.ndarray, np.ndarray]:
    """Walk forward: for each period, train on everything before it."""
    rows, probs = [], []
    for first, last in periods:
        past, now = df[df["date"] < first], df[(df["date"] >= first) & (df["date"] <= last)]
        rows.append(now.index.to_numpy())
        probs.append(make(**settings).fit(past).predict(now))
    return np.concatenate(rows), np.vstack(probs)


def _tune_one(df, name, settings):
    make, _ = GRIDS[name]
    rows, p = forecast(df, make, settings, TUNE)
    return name, settings, float(log_losses(target(df.loc[rows]), p).mean())


def tune(df: pd.DataFrame, jobs: int = 4) -> dict[str, list]:
    tasks = [(name, s) for name, (_, grid) in GRIDS.items() for s in options(grid)]
    done = joblib.Parallel(n_jobs=jobs)(joblib.delayed(_tune_one)(df, *t) for t in tasks)
    return {name: sorted(((loss, s) for n, s, loss in done if n == name), key=lambda t: t[0]) for name in GRIDS}


def choose(table: dict[str, dict]) -> str:
    """Lowest log loss. A rival within 0.001 wins if its calibration is better."""
    best = min(table, key=lambda n: table[n]["log_loss"])
    near = [n for n in table if table[n]["log_loss"] <= table[best]["log_loss"] + 0.001]
    return min(near, key=lambda n: table[n]["calibration_error"])


def run(root: Path) -> dict:
    everything = load(root / "data/features.csv")
    df = everything[everything["date"] <= CUTOFF].reset_index(drop=True)
    tuned = tune(df)
    best = {name: results[0][1] for name, results in tuned.items()}
    walked = joblib.Parallel(n_jobs=4)(joblib.delayed(forecast)(df, GRIDS[n][0], best[n], TEST) for n in GRIDS)
    probs = {n: p for n, (_, p) in zip(GRIDS, walked)}
    rows = walked[0][0]
    test = df.loc[rows]
    y, dates = target(test), test["date"].to_numpy()
    table = {n: scores(y, p) for n, p in probs.items()}
    against = {n: difference(y, p, probs["Elo only"], dates) for n, p in probs.items() if n != "Elo only"}
    groups = {"World Cup and continental finals": test["competition_class"].isin(["world_cup", "continental"]),
              "Qualifiers and Nations League": test["competition_class"].isin(["world_cup_qualifier", "continental_qualifier", "nations_league"]),
              "Friendlies": test["competition_class"] == "friendly", "Neutral venue": (test["host"] == 0) & (test["host_known"] == 1),
              "Between confederations": test["same_confederation"] == 0}
    by_group = {g: {"matches": int(m.sum()), **{n: float(log_losses(y, p)[m.to_numpy()].mean()) for n, p in probs.items()}}
                for g, m in groups.items()}
    winner = choose(table)
    out = root / "models/saved"
    out.mkdir(exist_ok=True)
    result = {"made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cutoff": CUTOFF, "chosen": winner,
              "settings": best, "tuning": {n: [[l, s] for l, s in r] for n, r in tuned.items()}, "test_period": [TEST[0][0], CUTOFF],
              "scores": table, "against_elo": against, "by_group": by_group,
              "calibration": {n: calibration_table(y, probs[n]) for n in {winner, "Elo only"}},
              "training_matches": len(df)}
    np.savez_compressed(out / "test_forecasts.npz", match_id=test["match_id"].to_numpy(), y=y, **{n: p for n, p in probs.items()})
    # The score model is always kept: the simulator needs goals as well as results.
    keep = {winner, "Poisson / Dixon-Coles", "Elo only"}
    # Once a forecast has been frozen, the model behind it stays as it is.
    frozen = [] if (out / "frozen.joblib").exists() and any((root / "forecasts").glob("wc2026_frozen_*.json")) else [("frozen", df)]
    for label, data in (*frozen, ("live", everything)):
        models = {n: GRIDS[n][0](**best[n]).fit(data) for n in keep}
        temp = out / f"{label}.tmp"
        joblib.dump({"models": models, "chosen": winner, "trained_to": data["date"].max(), "matches": len(data)}, temp)
        temp.replace(out / f"{label}.joblib")
    (out / "results.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result
