from scraper.discover import category_links, title_of, tournament_links


def test_only_sub_pages_of_the_same_tournament_are_followed():
    html = """<a href="/wiki/UEFA_Euro_2020_Group_A">x</a><a href="/wiki/UEFA_Euro_2020_qualifying_Group_B#Table">x</a>
    <a href="/wiki/UEFA_Euro_2016_Group_A">x</a><a href="/wiki/UEFA_Euro_2020_broadcasting_rights">x</a>
    <a href="/wiki/UEFA_Euro_2020_squads">x</a><a href="/w/index.php?title=UEFA_Euro_2020_Group_C">x</a>"""
    matches, squads = tournament_links(html, "UEFA_Euro_2020")
    assert matches == {"UEFA_Euro_2020_Group_A", "UEFA_Euro_2020_qualifying_Group_B"}
    assert squads == {"UEFA_Euro_2020_squads"}


def test_result_categories_are_followed_but_not_womens_or_youth():
    names = ["Category:National_association_football_team_results_by_team", "England_national_football_team_results_(1872–1899)",
             "Sweden_men's_national_football_team_results_(1920–1939)", "China_women's_national_football_team_results",
             "England_national_under-21_football_team_results", "Lists_of_national_futsal_team_results"]
    html = '<div id="mw-pages">' + "".join(f'<a href="/wiki/{n}">x</a>' for n in names) + "</div>"
    assert category_links(html) == set(names[:3])


def test_links_to_other_sites_are_ignored():
    assert title_of("https://example.com/wiki/X") is None
    assert title_of("https://en.wikipedia.org/wiki/Côte_d%27Ivoire") == "Côte_d'Ivoire"


def test_nations_league_division_pages_are_followed():
    html = '<a href="/wiki/2019%E2%80%9320_CONCACAF_Nations_League_B#Group_A">B</a>'
    matches, _ = tournament_links(html, "2019–20_CONCACAF_Nations_League")
    assert matches == {"2019–20_CONCACAF_Nations_League_B"}
