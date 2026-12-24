"""Bring the data and the live model up to date, without risking what already works.

Everything is built in data/refresh/work. Only when every check passes are the
new files moved into place, together, with the old ones put back if a move
fails. The frozen 2026 forecast and its model are never touched.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import pandas as pd
import yaml

from scraper.fetch import Fetcher, single_instance

log = logging.getLogger("refresh")
STEPS = ["Download new pages", "Read the matches", "Build and check the database", "Work out team form", "Train the live model", "Put the new files in place"]
FILES = ["data/interim/page_index.json", "data/interim/matches_raw.csv", "data/interim/squads_raw.csv", "data/interim/parse_report.json",
         "data/football.db", "data/features.csv", "reports/data_quality.md", "models/saved/live.joblib"]


class Refused(Exception):
    """The new data did not pass a check, so the old data stays."""


def status_path(root: Path) -> Path:
    return root / "data/refresh/status.json"


def read_status(root: Path) -> dict:
    try:
        status = json.loads(status_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "never"}
    if status["state"] == "running" and time.time() - status["beat"] > 900:
        status.update(state="failed", message="The refresh stopped without finishing. The last working data is still in use.")
    return status


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Progress(logging.Handler):
    """Writes the status file the app reads. Also refreshed by every log line."""
    def __init__(self, root: Path):
        super().__init__()
        self.path, self.data = status_path(root), {"state": "running", "started": _now(), "step": 0, "steps": STEPS, "message": "Starting", "pid": os.getpid()}
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, **change) -> None:
        self.data.update(change, beat=time.time())
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        for _ in range(20):                     # Windows refuses while the app is reading it
            try:
                return os.replace(temp, self.path)
            except PermissionError:
                time.sleep(0.05)

    def emit(self, record) -> None:
        if time.time() - self.data.get("beat", 0) > 1:
            self.write(message=record.getMessage()[:200])


def summary(db: Path) -> dict:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    n, usable, last = con.execute("SELECT count(*), sum(usable), max(CASE WHEN usable THEN date END) FROM matches").fetchone()
    con.close()
    return {"matches": n, "usable": usable, "last_match": last}


def swap_in(work: Path, root: Path, files=FILES) -> None:
    """Move all files into place, or none."""
    backup = root / "data/refresh/previous"
    shutil.rmtree(backup, ignore_errors=True)
    for name in files:
        if (root / name).exists():
            (backup / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, backup / name)
    done = []
    try:
        for name in files:
            done.append(name)
            for attempt in range(40):
                try:
                    os.replace(work / name, root / name)
                    break
                except PermissionError:
                    if attempt == 39:
                        raise
                    time.sleep(0.25)
    except OSError:
        for name in done:
            if (backup / name).exists():
                shutil.copy2(backup / name, root / name)
        raise


def fit_live(features: Path, root: Path, out: Path) -> dict:
    """Fit the chosen models again on all data. Settings stay as tuned on 2014-2019."""
    from models import zoo
    from models.dataset import load, target
    from models.metrics import log_losses
    from models.train import GRIDS
    result = json.loads((root / "models/saved/results.json").read_text(encoding="utf-8"))
    df, chosen, settings = load(features), result["chosen"], result["settings"]
    recent = (pd.Timestamp(df["date"].max()) - pd.Timedelta(days=180)).strftime("%Y-%m-%d")
    past, now = df[df["date"] < recent], df[df["date"] >= recent]
    loss = {n: float(log_losses(target(now), make.fit(past).predict(now)).mean())
            for n, make in ((chosen, GRIDS[chosen][0](**settings[chosen])), ("guessing", zoo.Frequencies()))}
    if not loss[chosen] < loss["guessing"]:
        raise Refused(f"the new model did no better than guessing on the last 180 days ({loss[chosen]:.3f} against {loss['guessing']:.3f})")
    models = {n: GRIDS[n][0](**settings[n]).fit(df) for n in {chosen, "Poisson / Dixon-Coles", "Elo only"}}
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"models": models, "chosen": chosen, "trained_to": df["date"].max(), "matches": len(df)}, out)
    return {"check_matches": len(now), "log_loss": loss[chosen], "log_loss_guessing": loss["guessing"]}


def _steps(root: Path, work: Path, progress: Progress, offline: bool, max_age_days: float) -> dict:
    from data.build import build_database
    from features.build import build_features, read_matches, read_squads, write_features
    from scraper.build import build
    from scraper.discover import discover, save_index
    interim, before = work / "data/interim", summary(root / "data/football.db")
    known = json.loads((root / "data/interim/page_index.json").read_text(encoding="utf-8"))

    def step(k):
        log.info(STEPS[k])
        progress.write(step=k, message=STEPS[k])
    step(0)
    config = yaml.safe_load((root / "config/scraper.yaml").read_text(encoding="utf-8"))
    sources = yaml.safe_load((root / "config/sources.yaml").read_text(encoding="utf-8"))
    fetcher = Fetcher(config, root / "data/raw", offline=offline)
    index, problems = discover(sources, fetcher, None if offline else timedelta(days=max_age_days))
    for problem in problems:
        log.warning("page problem: %s", problem)
    if len(index) < len(known["pages"]) * 0.99:
        raise Refused(f"only {len(index)} of {len(known['pages'])} known pages could be read")
    save_index(index, problems, interim / "page_index.json")
    step(1)
    build(root / "data/raw", interim, store=root / "data/interim/parsed")
    step(2)
    report = build_database(work, raw=root / "data/raw")
    wrong = {k: v for k, v in report["must_be_zero"].items() if v}
    after = summary(work / "data/football.db")
    if wrong:
        raise Refused(f"the new database failed these checks: {wrong}")
    if after["usable"] < before["usable"] * 0.999 or after["last_match"] < before["last_match"]:
        raise Refused(f"the new database has less than the old one ({after} against {before})")
    step(3)
    db = work / "data/football.db"
    rows, _ = build_features(read_matches(db), read_squads(db))
    write_features(rows, work / "data/features.csv")
    step(4)
    model = fit_live(work / "data/features.csv", root, work / "models/saved/live.joblib")
    step(5)
    swap_in(work, root)
    return {"before": before, "after": after, "downloads": fetcher.downloads, "page_problems": len(problems), **model}


def refresh(root: Path, offline: bool = False, max_age_days: float = 0.5) -> int:
    with single_instance(root / "data/raw/.lock"):
        progress = Progress(root)
        progress.write()
        handler = logging.FileHandler(root / "logs/refresh.log", mode="w", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logging.getLogger().addHandler(handler)
        logging.getLogger().addHandler(progress)
        work = root / "data/refresh/work"
        shutil.rmtree(work, ignore_errors=True)
        for folder in ("data/interim", "reports", "models/saved"):
            (work / folder).mkdir(parents=True, exist_ok=True)
        try:
            result = _steps(root, work, progress, offline, max_age_days)
        except Exception as exc:
            log.exception("refresh failed")
            why = str(exc) if isinstance(exc, Refused) else f"{type(exc).__name__}: {exc}"
            progress.write(state="failed", finished=_now(), message=f"Nothing was changed, the last working data is still in use. Reason: {why}")
            return 1
        finally:
            logging.getLogger().removeHandler(progress)
        new = result["after"]["usable"] - result["before"]["usable"]
        log.info("done: %s", result)
        progress.write(state="done", step=len(STEPS), finished=_now(), result=result,
                       message=f"{result['downloads']} pages downloaded, {new} new matches. Data now runs to {result['after']['last_match']}.")
        shutil.rmtree(work, ignore_errors=True)
        return 0


def start(root: Path) -> None:
    """Run the refresh as its own process, so closing the page does not stop it."""
    status_path(root).parent.mkdir(parents=True, exist_ok=True)
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, "-m", "scraper.cli", "refresh"], cwd=root, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)
