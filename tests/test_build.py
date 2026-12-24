import json
import os
from concurrent.futures.process import BrokenProcessPool

import pytest

from scraper.build import _parse_all, build
from scraper.fetch import Fetcher, wiki_url
from tests.test_fetch import box


def test_build_parses_every_indexed_page_and_reuses_saved_results(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    fetcher = Fetcher({"min_interval_seconds": 1.0, "user_agent": "t"}, raw, offline=True)
    out.mkdir()
    pages = []
    for i in range(6):
        url = wiki_url(f"Cup_{i}")
        fetcher._store(url, "<h2>Final</h2>" + (box("A", "B") if i else "nothing here"))
        pages.append(dict(title=f"Cup_{i}", name=f"Cup_{i}", seed=f"Cup_{i}", kind="tournament", depth=0, url=url,
                          competition="Cup", confederation="X", competition_kind="continental"))
    (out / "page_index.json").write_text(json.dumps({"pages": pages, "problems": []}), encoding="utf-8")
    report = build(raw, out)
    assert (report["pages"], report["match_rows"], report["pages_without_matches"]) == (6, 5, 1)
    stamps = {f: f.stat().st_mtime_ns for f in (out / "parsed").iterdir()}
    assert build(raw, out) == report
    assert stamps == {f: f.stat().st_mtime_ns for f in (out / "parsed").iterdir()}


def dies_once(job):
    """Kills its own process the first time, as a crash would."""
    if job["flag"] and not os.path.exists(job["flag"]):
        open(job["flag"], "w").close()
        os._exit(1)
    return job["n"]


def test_a_crashed_process_is_retried_without_losing_or_repeating_pages(tmp_path):
    jobs = [dict(n=n, flag=str(tmp_path / "died") if n == 4 else None) for n in range(10)]
    assert _parse_all(jobs, batch=5, worker=dies_once) == list(range(10))


def test_a_page_that_always_crashes_is_an_error(tmp_path):
    with pytest.raises(BrokenProcessPool):
        _parse_all([dict(n=0, flag=str(tmp_path / "missing" / "x"))], attempts=2, worker=always_dies)


def always_dies(job):
    os._exit(1)
