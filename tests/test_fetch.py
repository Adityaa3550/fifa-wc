import pytest
import requests

from scraper.fetch import Fetcher, FetchError, single_instance
from scraper.pipeline import scrape_tournament

CONFIG = dict(user_agent="test-bot/1.0", allowed_hosts=["en.wikipedia.org"], min_interval_seconds=1.1,
              timeout_seconds=5, max_attempts=3, backoff_base_seconds=5, backoff_max_seconds=60)
ROBOTS = "User-agent: *\nDisallow: /w/\n"
BASE = "https://en.wikipedia.org/wiki/"


class Response:
    def __init__(self, url, text="", status=200, headers=None):
        self.url, self.text, self.status_code = url, text, status
        self.content, self.headers = text.encode(), headers or {}


class Site:
    """A fake website and clock, so these tests never touch the network."""
    def __init__(self, pages):
        self.pages, self.headers, self.calls, self.now = pages, {}, [], 0.0

    def get(self, url, timeout):
        self.calls.append((self.now, url))
        if url.endswith("robots.txt"):
            return Response(url, ROBOTS)
        answer = self.pages[url]
        answer = answer.pop(0) if isinstance(answer, list) else answer
        if isinstance(answer, Exception):
            raise answer
        return answer

    def sleep(self, seconds):
        self.now += seconds


def make(tmp_path, pages, **kwargs):
    site = Site(pages)
    return site, Fetcher(CONFIG, tmp_path, session=site, sleep=site.sleep, clock=lambda: site.now, **kwargs)


def ok(name, text="<html>hi</html>"):
    return Response(BASE + name, text)


def test_requests_are_at_least_a_second_apart_and_identified(tmp_path):
    site, fetcher = make(tmp_path, {BASE + n: ok(n) for n in "ABC"})
    for n in "ABC":
        fetcher.get(BASE + n)
    times = [t for t, _ in site.calls]
    assert all(b - a >= 1.0 for a, b in zip(times, times[1:]))
    assert site.headers["User-Agent"] == "test-bot/1.0"


def test_rate_limit_cannot_be_configured_below_one_second(tmp_path):
    with pytest.raises(ValueError):
        Fetcher({**CONFIG, "min_interval_seconds": 0.2}, tmp_path)


def test_robots_and_unknown_hosts_are_refused_without_a_request(tmp_path):
    site, fetcher = make(tmp_path, {})
    for url in ("https://en.wikipedia.org/w/index.php", "https://example.com/x"):
        with pytest.raises(FetchError):
            fetcher.get(url)
    assert [u for _, u in site.calls] == ["https://en.wikipedia.org/robots.txt"]


def test_saved_pages_are_not_downloaded_again(tmp_path):
    _, first = make(tmp_path, {BASE + "A": ok("A")})
    original = first.get(BASE + "A")
    site, second = make(tmp_path, {})
    again = second.get(BASE + "A")
    assert again.from_cache and again.html == original.html and site.calls == []


def test_damaged_cache_is_fetched_again(tmp_path):
    _, first = make(tmp_path, {BASE + "A": ok("A")})
    first.get(BASE + "A")
    next(tmp_path.glob("*.html.gz")).write_bytes(b"cut off")
    _, second = make(tmp_path, {BASE + "A": ok("A", "<html>new</html>")})
    assert second.get(BASE + "A").html == "<html>new</html>"


def test_retry_after_is_obeyed(tmp_path):
    busy = Response(BASE + "A", status=429, headers={"Retry-After": "40"})
    site, fetcher = make(tmp_path, {BASE + "A": [busy, requests.ConnectionError(), ok("A")]})
    fetcher.get(BASE + "A")
    times = [t for t, u in site.calls if u.endswith("/A")]
    assert len(times) == 3 and times[1] - times[0] >= 40


def test_blocked_page_is_not_retried(tmp_path):
    site, fetcher = make(tmp_path, {BASE + "A": Response(BASE + "A", status=403)})
    with pytest.raises(FetchError, match="403"):
        fetcher.get(BASE + "A")
    assert len(site.calls) == 2  # robots.txt, then one attempt


def test_two_scrapers_cannot_run_together(tmp_path):
    with single_instance(tmp_path / ".lock"):
        with pytest.raises(RuntimeError):
            with single_instance(tmp_path / ".lock"):
                pass


def box(home, away):
    return (f'<div class="footballbox"><span class="fdate"><span class="bday">2000-01-01</span></span><table><tr>'
            f'<th class="fhome"><a>{home}</a></th><th class="fscore">1–0</th><th class="faway"><a>{away}</a></th>'
            f'</tr></table><div itemprop="location"><span itemprop="name address">Ground</span></div></div>')


def test_failed_page_is_reported_and_the_next_run_resumes(tmp_path):
    spec = dict(competition="Cup", hosts=[], expected_matches=2, expected_teams=4, squad_page="S",
                match_pages=[dict(path="A", stage="A"), dict(path="B", stage="B")])
    down = Response(BASE + "B", status=404)
    site, fetcher = make(tmp_path / "raw", {BASE + "A": ok("A", box("P", "Q")), BASE + "B": down, BASE + "S": ok("S")})
    report = scrape_tournament("cup", spec, fetcher, tmp_path / "out")
    assert report["matches"] == 1
    assert any("404" in p for p in report["problems"])
    assert "expected 2 matches, got 1" in report["problems"]

    site, fetcher = make(tmp_path / "raw", {BASE + "B": ok("B", box("R", "T"))})
    report = scrape_tournament("cup", spec, fetcher, tmp_path / "out")
    assert report["matches"] == 2
    assert not any(u.endswith("/A") for _, u in site.calls)
