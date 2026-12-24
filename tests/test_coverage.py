from scraper.coverage import group_matches, name_key, score_seen, unclear_pages


def row(home, hs, as_, away, url, layout="footballbox", date="2000-01-01"):
    return dict(date=date, home=home, away=away, home_score=str(hs), away_score=str(as_), source_url=url, layout=layout)


def test_same_match_is_grouped_whatever_the_order_or_spelling():
    rows = [row("USA", 1, 2, "Côte d'Ivoire", "a"), row("Ivory Coast", 2, 1, "United States", "b")]
    groups = group_matches(rows)
    assert len(groups) == 1 and len({score_seen(r) for r in rows}) == 1


def test_a_list_that_prints_home_goals_first_is_flagged():
    rows = []
    for day in range(1, 11):
        date = f"2000-01-{day:02d}"
        rows.append(row("B", 1, 0, "A", "good", date=date))
        rows.append(row("A", 1, 0, "B", "list", "list_own_team_first", date))
    assert unclear_pages(group_matches(rows)) == {"list": {"compared": 10, "reversed": 10}}


def test_name_key():
    assert name_key("Türkiye") == "turkey" and name_key("Curaçao") == "curacao"
