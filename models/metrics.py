"""Scores for probability forecasts. Columns are home win, draw, away win."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import f1_score


def log_losses(y, p):
    return -np.log(np.clip(p[np.arange(len(y)), y], 1e-15, 1))


def brier(y, p):
    return float(((p - np.eye(3)[y]) ** 2).sum(1).mean())


def rps(y, p):
    """Ranked probability score: a draw is closer to a win than a loss is."""
    gap = np.cumsum(p, 1)[:, :2] - np.cumsum(np.eye(3)[y], 1)[:, :2]
    return float((gap ** 2).sum(1).mean() / 2)


def calibration_table(y, p, bins=10):
    """(outcome, bin, matches, mean forecast, share that happened)."""
    out = []
    for k in range(3):
        place = np.minimum((p[:, k] * bins).astype(int), bins - 1)
        for b in range(bins):
            hit = place == b
            if hit.any():
                out.append((k, b, int(hit.sum()), float(p[hit, k].mean()), float((y[hit] == k).mean())))
    return out


def calibration_error(y, p):
    """Average gap between forecast and reality over all three outcomes."""
    table = calibration_table(y, p)
    return sum(n * abs(f - s) for _, _, n, f, s in table) / sum(n for _, _, n, _, _ in table)


def scores(y, p) -> dict:
    pick = p.argmax(1)
    return {"matches": len(y), "log_loss": float(log_losses(y, p).mean()), "brier": brier(y, p), "rps": rps(y, p),
            "accuracy": float((pick == y).mean()), "macro_f1": float(f1_score(y, pick, average="macro", labels=[0, 1, 2], zero_division=0)),
            "calibration_error": calibration_error(y, p)}


def difference(y, p, q, dates, draws=2000, seed=0) -> tuple[float, float, float]:
    """Log loss of p minus q, with a 95% interval. Whole match days are resampled together."""
    gap = log_losses(y, p) - log_losses(y, q)
    _, day = np.unique(np.asarray(dates), return_inverse=True)
    total, count = np.bincount(day, gap), np.bincount(day)
    pick = np.random.default_rng(seed).integers(0, len(total), (draws, len(total)))
    means = total[pick].sum(1) / count[pick].sum(1)
    return float(gap.mean()), *map(float, np.quantile(means, [0.025, 0.975]))
