"""Turn the feature table into model inputs.

The host is always put first. At a neutral venue the order of the teams means
nothing, so predictions there average both orders (see zoo.predict).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from features.elo import load_config

CUTOFF = "2026-06-10"          # the last day the frozen model may learn from
START = "1990-01-01"
CLASSES = ["H", "D", "A"]
PAIRED = ["points5", "points10", "surprise10", "matches_year", "confed_edge", "squad_age", "squad_caps"]


def swap(df: pd.DataFrame) -> pd.DataFrame:
    """The same matches with the two teams in the other order."""
    names = {c: "away_" + c[5:] if c.startswith("home_") else "home_" + c[5:] for c in df if c.startswith(("home_", "away_"))}
    out = df.rename(columns={**names, "home": "away", "away": "home"})
    out["elo_diff"], out["host"] = -df["elo_diff"], -df["host"]
    if "result_90" in df:
        out["result_90"] = df["result_90"].map({"H": "A", "A": "H", "D": "D"})
    return out[df.columns]


def host_first(df: pd.DataFrame) -> pd.DataFrame:
    away = df["host"] == -1
    return pd.concat([df[~away], swap(df[away])]).sort_index() if away.any() else df


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, keep_default_na=True)
    return host_first(df[df["date"] >= START].reset_index(drop=True))


def inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Model columns. Every one is known before the match."""
    x = pd.DataFrame(index=df.index)
    x["edge"] = df["elo_diff"] + load_config()["home_advantage"] * df["host"]
    x["abs_edge"] = x["edge"].abs()
    x["host"], x["host_known"] = df["host"], df["host_known"]
    x["importance"], x["same_confederation"] = df["importance"], df["same_confederation"]
    x["elo_mean"] = (df["home_elo"] + df["away_elo"]) / 2 - 1500
    for c in PAIRED:
        x["d_" + c] = (df["home_" + c] - df["away_" + c]).fillna(0.0)
    x["squads_known"] = (df["home_squad_age"].notna() & df["away_squad_age"].notna()).astype(int)
    for c in ("home_attack10", "home_defence10", "away_attack10", "away_defence10"):
        x[c] = df[c].fillna(0.0)
    rest = lambda c: np.log1p(df[c].clip(1, 60).fillna(60))
    x["d_rest"] = rest("home_rest_days") - rest("away_rest_days")
    x["least_played"] = np.log1p(df[["home_played", "away_played"]].min(axis=1).clip(upper=100))
    return x


def target(df: pd.DataFrame) -> np.ndarray:
    return df["result_90"].map({c: i for i, c in enumerate(CLASSES)}).to_numpy()


def recency(df: pd.DataFrame, half_life: float | None) -> np.ndarray:
    """Older matches count less. `half_life` is in years."""
    if not half_life:
        return np.ones(len(df))
    days = pd.to_datetime(df["date"])
    return 0.5 ** ((days.max() - days).dt.days.to_numpy() / 365.25 / half_life)
