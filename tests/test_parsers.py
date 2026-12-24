import gzip
from pathlib import Path

import pytest

from scraper.parsers.wikipedia import ParseError, parse_matches, parse_squads, parse_standings

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return gzip.decompress((FIXTURES / f"{name}.html.gz").read_bytes()).decode("utf-8")


@pytest.fixture(scope="module")
def knockout():
    return parse_matches(load("wc2022_knockout_stage"))


def find(rows, home, away):
    return next(r for r in rows if (r["home"], r["away"]) == (home, away))


def test_group_match():
    row = find(parse_matches(load("wc2022_group_c"), "Group C"), "Argentina", "Saudi Arabia")
    assert (row["date"], row["home_score"], row["away_score"]) == ("2022-11-22", 1, 2)
    assert not row["extra_time"] and row["home_pens"] is None
    assert row["venue"] == "Lusail Stadium, Lusail"


def test_group_matches_add_up_to_the_published_table():
    html = load("wc2022_group_c")
    totals = {}
    for r in parse_matches(html, "Group C"):
        for team, gf, ga in ((r["home"], r["home_score"], r["away_score"]),
                             (r["away"], r["away_score"], r["home_score"])):
            t = totals.setdefault(team, dict(Pld=0, W=0, D=0, L=0, GF=0, GA=0))
            t["Pld"] += 1; t["GF"] += gf; t["GA"] += ga
            t["W" if gf > ga else "D" if gf == ga else "L"] += 1
    assert totals == parse_standings(html)


def test_final_has_extra_time_penalties_and_90_minute_score(knockout):
    row = find(knockout, "Argentina", "France")
    assert row["stage"] == "Final"
    assert (row["home_score"], row["away_score"]) == (3, 3)
    assert (row["home_score_90"], row["away_score_90"]) == (2, 2)
    assert row["extra_time"] and (row["home_pens"], row["away_pens"]) == (4, 2)


def test_knockout_shape(knockout):
    assert len(knockout) == 16
    assert sum(r["extra_time"] for r in knockout) == 5
    assert sum(r["home_pens"] is not None for r in knockout) == 5


def test_squads():
    rows = parse_squads(load("wc2022_squads"))
    assert len({r["team"] for r in rows}) == 32
    messi = next(r for r in rows if r["player"] == "Lionel Messi")
    assert (messi["team"], messi["position"], messi["date_of_birth"]) == ("Argentina", "FW", "1987-06-24")
    assert not any("captain" in r["player"] for r in rows)


def test_unreadable_page_is_an_error_not_an_empty_result():
    with pytest.raises(ParseError):
        parse_matches("<html><body>maintenance</body></html>")


def test_extra_time_goals_that_do_not_add_up_leave_90_minutes_missing():
    html = """<div class="footballbox"><div class="fdate"><span class="bday">2000-01-01</span></div>
    <table><tr><th class="fhome"><a>A</a></th><th class="fscore">2–1 (a.e.t.)</th><th class="faway"><a>B</a></th></tr>
    <tr class="fgoals"><td class="fhgoal">X 10'</td><td></td><td class="fagoal">Y 20'</td></tr></table></div>"""
    row = parse_matches(html, "Final")[0]
    assert row["home_score"] == 2 and row["home_score_90"] is None


@pytest.mark.parametrize("level", ["h2", "h3"])
def test_squad_team_is_read_from_either_heading_level(level):
    html = (f"<{level}>Egypt</{level}><table><tr><th>No.</th><th>Pos.</th><th>Player</th><th>Caps</th><th>Club</th></tr>"
            '<tr class="nat-fs-player"><td>1</td><td>GK</td><th>A Player</th><td></td><td>Club</td></tr></table>')
    row = parse_squads(html)[0]
    assert row["team"] == "Egypt" and row["caps"] is None and row["goals"] is None
