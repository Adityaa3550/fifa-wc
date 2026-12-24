"""Command line entry point: wc scrape wc2022"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import timedelta
from pathlib import Path

import yaml

from .build import build
from .coverage import coverage
from .discover import discover, save_index
from .fetch import Fetcher, single_instance
from .pipeline import scrape_tournament

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wc")
    commands = parser.add_subparsers(dest="command", required=True)
    scrape = commands.add_parser("scrape", help="crawl, parse and clean everything, or one tournament if named")
    scrape.add_argument("tournament", nargs="?")
    scrape.add_argument("--offline", action="store_true", help="use saved pages only")
    scrape.add_argument("--max-age-days", type=float,
                        help="download again any page saved longer ago than this")
    crawl = commands.add_parser("crawl", help="find and download every page in config/sources.yaml")
    crawl.add_argument("--offline", action="store_true", help="use saved pages only")
    crawl.add_argument("--max-age-days", type=float,
                       help="download current pages again if saved longer ago than this")
    commands.add_parser("parse", help="turn every saved page into rows in data/interim")
    commands.add_parser("clean", help="merge the rows into data/football.db and write the quality report")
    commands.add_parser("features", help="describe both teams before every match, in data/features.csv")
    commands.add_parser("train", help="build the features if needed, then tune, compare and save the models (about 3 minutes)")
    simulate_ = commands.add_parser("simulate", help="simulate 2026 as of 10 June 2026 and write reports/simulation.csv")
    simulate_.add_argument("--runs", type=int, default=10000)
    simulate_.add_argument("--seed", type=int, default=2026)
    freeze_ = commands.add_parser("freeze", help="simulate the 2026 World Cup as of 10 June 2026 and save it, once")
    freeze_.add_argument("--runs", type=int, default=50000)
    commands.add_parser("compare", help="compare the frozen 2026 forecast with the real results")
    refresh_ = commands.add_parser("refresh", help="fetch new results and update the live model (the app runs this too)")
    refresh_.add_argument("--offline", action="store_true", help="use saved pages only")
    refresh_.add_argument("--max-age-days", type=float, default=0.5, help="download current pages again if saved longer ago than this")
    commands.add_parser("app", help="open the Streamlit app")
    args = parser.parse_args(argv)

    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(ROOT / "logs/scrape.log", encoding="utf-8")])
    if args.command == "refresh":
        from pipeline.refresh import read_status, refresh
        code = refresh(ROOT, args.offline, args.max_age_days)
        print(read_status(ROOT)["message"])
        return code
    if args.command == "app":
        import subprocess
        import sys
        return subprocess.call([sys.executable, "-m", "streamlit", "run", "app/main.py"], cwd=ROOT)
    config = yaml.safe_load((ROOT / "config/scraper.yaml").read_text(encoding="utf-8"))
    tournaments = yaml.safe_load((ROOT / "config/tournaments.yaml").read_text(encoding="utf-8"))
    if args.command == "crawl":
        sources = yaml.safe_load((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))
        age = None if args.max_age_days is None else timedelta(days=args.max_age_days)
        with single_instance(ROOT / "data/raw/.lock"):
            fetcher = Fetcher(config, ROOT / "data/raw", offline=args.offline)
            index, problems = discover(sources, fetcher, age)
        save_index(index, problems, ROOT / "data/interim/page_index.json")
        print(f"{len(index)} pages indexed, {fetcher.downloads} downloads, {len(problems)} problems")
        for problem in problems:
            print(" -", problem)
        return 1 if problems else 0
    if args.command == "parse":
        print(json.dumps(build(ROOT / "data/raw", ROOT / "data/interim"), indent=2, ensure_ascii=False))
        summary = coverage(ROOT / "data/interim")
        for key in ("different_matches", "seen_on_two_or_more_pages", "pages_disagree_on_score",
                    "matches_only_on_unclear_pages", "senior_rows_without_date"):
            print(f"{key}: {summary[key]}")
        return 0
    if args.command == "clean":
        from data.build import build_database
        result = build_database(ROOT)
        print(json.dumps({k: v for k, v in result.items() if k != "very_high_scores"}, indent=1, ensure_ascii=False))
        return 1 if any(result["must_be_zero"].values()) else 0
    if args.command == "features":
        from features.build import build_features, read_matches, read_squads, write_features
        from features.report import write as write_feature_report
        db = ROOT / "data/football.db"
        rows, tracker = build_features(read_matches(db), read_squads(db))
        write_features(rows, ROOT / "data/features.csv")
        print(json.dumps(write_feature_report(rows, db, tracker, ROOT / "reports/features.md"), indent=1, ensure_ascii=False))
        return 0
    if args.command == "train":
        db, features = ROOT / "data/football.db", ROOT / "data/features.csv"
        if not features.exists() or features.stat().st_mtime < db.stat().st_mtime:
            main(["features"])
        from models.report import write as write_model_report
        from models.train import run
        result = run(ROOT)
        write_model_report(ROOT)
        print(f"chosen: {result['chosen']}")
        for name, s in sorted(result["scores"].items(), key=lambda t: t[1]["log_loss"]):
            print(f"{name:24} log loss {s['log_loss']:.4f}  accuracy {s['accuracy']:.3f}")
        return 0
    if args.command == "simulate":
        import pandas as pd

        from simulation.engine import ROUNDS, simulate
        from simulation.freeze import prepare
        _, fmt, strength, _ = prepare(ROOT)
        table = pd.DataFrame(simulate(fmt, strength, args.runs, args.seed)["teams"])
        table.to_csv(ROOT / "reports/simulation.csv", index=False, encoding="utf-8-sig")
        print(table[["team", *ROUNDS]].head(10).to_string(index=False, float_format="{:.1%}".format))
        return 0
    if args.command == "freeze":
        from simulation.freeze import freeze
        print(f"saved {freeze(ROOT, args.runs)}")
        return 0
    if args.command == "compare":
        from simulation.compare import compare
        compare(ROOT)
        print("wrote reports/report_card_2026.md")
        return 0
    if args.tournament is None:
        age = [] if args.max_age_days is None else ["--max-age-days", str(args.max_age_days)]
        return main(["crawl", *age, *(["--offline"] if args.offline else [])]) or main(["parse"]) or main(["clean"])
    if args.tournament not in tournaments:
        parser.error(f"unknown tournament; choose from {', '.join(tournaments)}")

    max_age = None if args.max_age_days is None else timedelta(days=args.max_age_days)
    with single_instance(ROOT / "data/raw/.lock"):
        fetcher = Fetcher(config, ROOT / "data/raw", offline=args.offline)
        report = scrape_tournament(args.tournament, tournaments[args.tournament], fetcher,
                                   ROOT / "data/interim", max_age)
    print(f"{report['matches']} matches, {report['teams']} teams, {report['players']} players, "
          f"{report['downloads']} downloads, {len(report['problems'])} problems")
    for problem in report["problems"]:
        print(" -", problem)
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
