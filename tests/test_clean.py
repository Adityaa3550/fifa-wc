"""Phase 2 rules, on small rows written by hand in the raw file's shape."""
import sqlite3

import pytest

from data.clean import clean_matches, mark_clashes, split_qualifiers, untrusted
from data.competitions import classify_label, set_aside
from data.official import matches_played
from data.store import squad_rows, write
from data.teams import Teams

TEAMS = Teams()
BLANK = dict.fromkeys(["home_score_90", "away_score_90", "home_pens", "away_pens", "competition", "competition_kind",
                       "qualifier", "stage", "competition_text", "venue", "location", "neutral", "side_known"], "")


def row(date, home, hs, as_, away, page="Brazil_national_football_team_results", **extra):
    return {**BLANK, "date": date, "home": home, "away": away, "home_score": str(hs), "away_score": str(as_),
            "extra_time": "False", "page_kind": "team_results", "layout": "collapsible",
            "source_url": f"https://en.wikipedia.org/wiki/{page}", "source_revision": "1", "scraped_at": "2026-12-24", **extra}


def cup(date, home, hs, as_, away, **extra):
    return row(date, home, hs, as_, away, **{"page": "2022_FIFA_World_Cup", "page_kind": "tournament", "layout": "footballbox",
               "competition": "2022 FIFA World Cup", "competition_kind": "world_cup", "qualifier": "False", **extra})


def clean(*rows):
    return clean_matches(list(rows), TEAMS)


# ---- names
@pytest.mark.parametrize("raw, date, team", [
    ("USA", "2020-01-01", "United States"), ("Côte d'Ivoire", "2020-01-01", "Ivory Coast"),
    ("Zaire", "1974-06-14", "DR Congo"), ("West Germany", "1974-07-07", "Germany"),
    ("East Germany", "1974-06-22", "East Germany"), ("Yugoslavia", "1990-06-10", "Yugoslavia"),
    ("Yugoslavia", "1998-06-14", "Serbia"), ("Serbia", "1974-06-13", "Yugoslavia"),
    ("Russia", "1970-01-01", "Soviet Union"), ("Russia", "2018-06-14", "Russia"),
    ("Republic of China", "1936-08-06", "China"), ("Republic of China", "1960-10-16", "Chinese Taipei"),
    ("People’s Republic of Kampuchea", "1980-01-01", "Cambodia"), ("Brazil U23", "2020-01-01", None)])
def test_names(raw, date, team):
    assert TEAMS.resolve(raw, date) == team


def test_ireland_depends_on_the_opponent_and_page():
    assert TEAMS.pair("England", "Ireland", "1935-02-06", "England_x")[1] == "Northern Ireland"
    assert TEAMS.pair("Ireland", "Argentina", "1951-05-13", "Argentina_x")[0] == "Republic of Ireland"
    assert TEAMS.pair("Ireland", "France", "1951-05-12", "Northern_Ireland_national_football_team_results")[0] == "Northern Ireland"


def test_every_successor_is_a_listed_team():
    assert all(s in TEAMS.confederation for v in TEAMS.former.values() for s in v["successors"])


# ---- merging
def test_copies_become_one_match_whatever_the_order():
    out = clean(row("2010-01-01", "Brazil", 2, 1, "Chile"), row("2010-01-01", "Chile", 1, 2, "Brazil", "Chile_national_football_team_results"))
    m, = out["matches"]
    assert (m["home"], m["home_score"], m["away_score"], m["score_status"]) == ("Brazil", 2, 1, "agreed")


def test_a_one_day_slip_is_joined_but_a_rematch_on_the_same_page_is_not():
    slip = clean(row("2010-01-01", "Brazil", 2, 1, "Chile"), row("2010-01-02", "Brazil", 2, 1, "Chile", "Chile_national_football_team_results"))
    assert len(slip["matches"]) == 1 and slip["matches"][0]["other_dates"]
    rematch = clean(row("2010-01-01", "Brazil", 2, 1, "Chile"), row("2010-01-02", "Brazil", 2, 1, "Chile"))
    assert len(rematch["matches"]) == 2


def test_different_scores_weeks_apart_stay_two_matches():
    out = clean(row("2010-01-01", "Brazil", 2, 1, "Chile"), row("2010-01-20", "Chile", 0, 0, "Brazil", "Chile_national_football_team_results"))
    assert len(out["matches"]) == 2


def test_majority_then_tournament_page_then_disputed():
    a = row("2022-12-01", "Brazil", 2, 1, "Chile")
    b = row("2022-12-01", "Brazil", 3, 1, "Chile", "Chile_national_football_team_results")
    c = row("2022-12-01", "Brazil", 2, 1, "Chile", "Brazil_national_football_team_results_(2020)")
    assert (clean(a, b, c)["matches"][0]["home_score"], clean(a, b, c)["matches"][0]["score_status"]) == (2, "majority")
    m, = clean(a, cup("2022-12-01", "Brazil", 3, 1, "Chile"))["matches"]
    assert (m["home_score"], m["score_status"]) == (3, "tournament_page")
    m, = clean(a, b)["matches"]
    assert (m["home_score"], m["result_90"], m["score_status"]) == (None, None, "disputed")


def test_extra_time_counts_as_level_after_90_minutes():
    m, = clean(cup("2022-12-18", "Argentina", 3, 3, "France", extra_time="True", home_score_90="2", away_score_90="2",
                   home_pens="4", away_pens="2"))["matches"]
    assert (m["result_90"], m["home_score_90"], m["home_pens"]) == ("D", 2, 4)
    m, = clean(cup("2022-12-10", "Argentina", 1, 0, "France", extra_time="True"))["matches"]
    assert (m["result_90"], m["home_score_90"]) == ("D", None)


# ---- place
def test_host_side():
    def side(home, away, location):
        return clean(row("2010-01-01", home, 1, 0, away, location=location))["matches"][0]["host_side"]
    assert side("Brazil", "Chile", "Rio de Janeiro, Brazil") == "home"
    assert side("Brazil", "Chile", "Santiago, Chile") == "away"
    assert side("Brazil", "Chile", "Miami, Florida") == "neutral"
    assert side("Brazil", "Chile", "Stadium, City (H)") == "home"
    assert side("Brazil", "Chile", "") == "unknown"


# ---- labels
@pytest.mark.parametrize("text, klass", [
    ("International Friendly", "friendly"), ("1998 W.C. Q", "world_cup_qualifier"), ("2014 FWCQ", "world_cup_qualifier"),
    ("2026 FIFA World Cup", "world_cup"), ("EURO Q", "continental_qualifier"), ("2019 AFC Asian Cup", "continental"),
    ("2005 SAFF Gold Cup", "other_tournament"), ("2020 CHAN Q", "other_tournament"),
    ("2018–19 UEFA Nations League C", "nations_league"), ("Merdeka Tournament", "other_tournament"), ("", "unknown")])
def test_labels(text, klass):
    assert classify_label(text) == klass


def test_set_aside():
    assert set_aside("Unofficial Friendly", "1995-01-01") and set_aside("2006 Asian Games", "2006-12-01")
    assert set_aside("1998 Asian Games", "1998-12-01") is None and set_aside("2004 South Asian Games", "2004-04-01")


# ---- trust
def test_untrusted_pages():
    assert untrusted({("bad", "1990s"): (83, 14), ("few", "1990s"): (5, 0), ("good", "1990s"): (50, 48)}) == {("bad", "1990s")}


def test_weak_match_on_a_busy_day_is_flagged():
    def m(home, away, *teams):
        return {"date": "2010-01-01", "home": home, "away": away, "rows": [{"page_team": t} for t in teams]}
    strong, weak = m("Brazil", "Chile", "Brazil", "Chile"), m("Brazil", "Peru", "Peru")
    mark_clashes([strong, weak])
    assert strong["flag"] is None and weak["flag"]


def test_early_rounds_on_a_finals_page_are_qualifying():
    group = [{"date": f"1968-0{i}-01", "competition": "UEFA Euro 1968", "competition_class": "continental",
              "rows": [{"page_kind": "tournament"}]} for i in (6, 4, 5)]
    assert split_qualifiers(group, {"UEFA Euro 1968": 1}) == {"UEFA Euro 1968": 2}
    assert [g["competition_class"] for g in group] == ["continental", "continental_qualifier", "continental_qualifier"]


def test_stated_total_is_read_from_the_summary_box():
    assert matches_played('<table class="infobox"><tr><th>Matches&nbsp;played</th>\n<td id="x">64</td>') == 64
    assert matches_played("<p>Matches played 3</p>") is None


# ---- database
SQUAD = dict(competition="2022 FIFA World Cup", team="USA", shirt_number="1", position="GK", player="Ann Example *",
             date_of_birth="1995-01-01", caps="", goals="0", club="", source_url="u", source_revision="1", scraped_at="2026-12-24")


def test_squads_keep_missing_values_missing():
    players, squads, notes = squad_rows([SQUAD, SQUAD, {**SQUAD, "player": "Bo", "date_of_birth": "1928-00-00"}], TEAMS,
                                        {"2022 FIFA World Cup": "2022-11-20"})
    assert players[0][1:] == ("Ann Example", "1995-01-01") and len(squads) == 2
    assert squads[0][6:10] == (None, 0, None, 27.89) and squads[1][9] is None
    assert notes["player listed twice in one squad"] == 1


def test_database_is_complete_and_linked(tmp_path):
    out = clean(cup("2022-11-24", "Brazil", 2, 0, "Serbia"), row("2022-11-24", "Brazil", 2, 0, "Serbia"),
                row("2022-01-01", "Brazil", 1, 0, "Santos FC"))
    log = [dict(url="u", kind="tournament", competition="c", revision_id="1", scraped_at="2026-12-24", sha256="x")]
    write(tmp_path / "f.db", TEAMS, out, [SQUAD], log)
    db = sqlite3.connect(tmp_path / "f.db")
    count = lambda t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    assert [count(t) for t in ("matches", "match_sources", "squads", "players", "scrape_log", "left_out")] == [1, 2, 1, 1, 1, 1]
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    db.close()
