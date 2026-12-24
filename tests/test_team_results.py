import pytest

from scraper.parsers.dates import read_date
from scraper.parsers.team_results import parse_team_results, team_from_title


@pytest.mark.parametrize("text, year, expected", [
    ("5 March 1967", None, "1967-03-05"), ("January 14, 1945", None, "1945-01-14"),
    ("15 November 2006 19:30 SGT", None, "2006-11-15"), ("1 Sept. 1990", None, "1990-09-01"),
    ("19 January 2023 (2023-01-19)", None, "2023-01-19"), ("5 September", 2020, "2020-09-05"),
    ("5 September", None, None), ("31 February 1990", None, None), ("Not played", 1990, None), (None, 1990, None)])
def test_dates(text, year, expected):
    assert read_date(text, year) == expected


def test_team_name_from_title():
    assert team_from_title("Sweden_men's_national_football_team_results_(1920–1939)") == "Sweden"
    assert team_from_title("Republic_of_Ireland_national_football_team_results") == "Republic of Ireland"


def table(rows, head="<th>Date</th><th>Venue</th><th>Opponents</th><th>Score</th><th>Competition</th>"):
    return f'<h2>1999</h2><table class="wikitable"><tr>{head}</tr>{rows}</table>'


def test_own_team_first_list_is_turned_round_for_away_games():
    rows, skipped = parse_team_results(table(
        "<tr><td>2 March</td><td>Buenos Aires (A)</td><td>Argentina</td><td>1–2 (4–3 p)</td><td>Friendly</td></tr>"
        "<tr><td>9 March</td><td>Paris (N)</td><td>France</td><td>Cancelled</td><td>Friendly</td></tr>"), "Brazil")
    row = rows[0]
    assert (row["date"], row["home"], row["home_score"], row["away_score"], row["away"]) == ("1999-03-02", "Argentina", 2, 1, "Brazil")
    assert (row["home_pens"], row["away_pens"]) == (3, 4)
    assert len(rows) == 1 and "Cancelled" in skipped[0]


def test_side_is_marked_unknown_when_the_table_does_not_say():
    rows, _ = parse_team_results(table(
        "<tr><td>2 March 1999</td><td>Paris</td><td>France</td><td>1–0</td><td>Friendly</td></tr>"), "Brazil")
    assert rows[0]["side_known"] is False and rows[0]["neutral_mark"] is None


def test_merged_date_cells_apply_to_every_row_they_cover():
    rows, _ = parse_team_results(table(
        '<tr><td rowspan="2">2 March 1999</td><td>Paris (N)</td><td>France</td><td>1–0</td><td>Friendly</td></tr>'
        "<tr><td>Paris (N)</td><td>Spain</td><td>0–0</td><td>Friendly</td></tr>"), "Brazil")
    assert [r["date"] for r in rows] == ["1999-03-02"] * 2 and rows[1]["away"] == "Spain"


def test_more_date_formats():
    assert read_date("15-10-1980 1982 W.C. Q", 1980) == "1980-10-15"
    assert read_date("15-10-1980", 1981) is None  # disagrees with the page heading
    assert read_date("09-Jan-00") == "2000-01-09" and read_date("09-Jan-74") == "1974-01-09"


def test_match_details_nested_in_a_cell_are_not_read_as_matches():
    nested = "<table><tr><td>GK</td><td>1</td><td>2–2</td></tr></table>"
    rows, skipped = parse_team_results(table(
        f"<tr><td>8 March 1992</td><td>Mexico City</td><td>CIS</td><td>4–0</td><td>Friendly {nested}</td></tr>"), "Mexico")
    assert len(rows) == 1 and not skipped
