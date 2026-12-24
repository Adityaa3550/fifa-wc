# Feature report

Made by `wc features`. Elo settings are in `config/elo.yaml`.

- Rows: 45,175 matches. From 1990 to 2026-06-10: 29,370. 2026 World Cup: 104.

## How often each feature is known

| Feature | 1990 to 10 June 2026 | 2026 World Cup |
|---|---|---|
| elo_diff | 100.0% | 100.0% |
| elo_expected | 100.0% | 100.0% |
| host | 100.0% | 100.0% |
| host_known | 100.0% | 100.0% |
| importance | 100.0% | 100.0% |
| same_confederation | 100.0% | 100.0% |
| home_elo | 100.0% | 100.0% |
| away_elo | 100.0% | 100.0% |
| home_played | 100.0% | 100.0% |
| away_played | 100.0% | 100.0% |
| home_points5 | 99.9% | 100.0% |
| away_points5 | 100.0% | 100.0% |
| home_points10 | 99.9% | 100.0% |
| away_points10 | 100.0% | 100.0% |
| home_surprise10 | 99.9% | 100.0% |
| away_surprise10 | 100.0% | 100.0% |
| home_scored10 | 99.9% | 100.0% |
| away_scored10 | 100.0% | 100.0% |
| home_conceded10 | 99.9% | 100.0% |
| away_conceded10 | 100.0% | 100.0% |
| home_attack10 | 99.9% | 100.0% |
| away_attack10 | 99.9% | 100.0% |
| home_defence10 | 99.9% | 100.0% |
| away_defence10 | 99.9% | 100.0% |
| home_rest_days | 99.9% | 100.0% |
| away_rest_days | 100.0% | 100.0% |
| home_matches_year | 100.0% | 100.0% |
| away_matches_year | 100.0% | 100.0% |
| home_confed_edge | 100.0% | 100.0% |
| away_confed_edge | 99.9% | 100.0% |
| home_squad_age | 9.5% | 100.0% |
| away_squad_age | 9.4% | 100.0% |
| home_squad_caps | 6.8% | 100.0% |
| away_squad_caps | 6.7% | 100.0% |
| home_squad_caps_known | 9.5% | 100.0% |
| away_squad_caps_known | 9.5% | 100.0% |

## Elo on 2026-06-10, the day before the World Cup (teams active since 2024)

| Rank | Team | Elo | At the World Cup |
|---|---|---|---|
| 1 | Spain | 1890 | yes |
| 2 | Argentina | 1868 | yes |
| 3 | France | 1809 | yes |
| 4 | England | 1770 | yes |
| 5 | Brazil | 1763 | yes |
| 6 | Colombia | 1745 | yes |
| 7 | Portugal | 1733 | yes |
| 8 | Netherlands | 1700 | yes |
| 9 | Ecuador | 1696 | yes |
| 10 | Germany | 1687 | yes |
| 11 | Japan | 1677 | yes |
| 12 | Uruguay | 1671 | yes |
| 13 | Croatia | 1660 | yes |
| 14 | Belgium | 1650 | yes |
| 15 | Mexico | 1648 | yes |
| 16 | Turkey | 1634 | yes |
| 17 | Switzerland | 1634 | yes |
| 18 | Norway | 1631 | yes |
| 19 | Italy | 1628 | no |
| 20 | Senegal | 1618 | yes |
| 21 | Denmark | 1611 | no |
| 22 | Morocco | 1585 | yes |
| 23 | Paraguay | 1584 | yes |
| 24 | Australia | 1580 | yes |
| 25 | Austria | 1575 | yes |
| 26 | Canada | 1572 | yes |
| 27 | Iran | 1570 | yes |
| 28 | Ukraine | 1552 | no |
| 29 | South Korea | 1550 | yes |
| 30 | Algeria | 1538 | yes |

## Is a confederation over- or underrated?

Actual minus expected result (win 1, draw 0.5) in matches between confederations, 2006 to 10 June 2026.
Below zero means Elo rated that confederation too high.

| Confederation | Matches | Gap per match |
|---|---|---|
| OFC | 166 | -0.289 |
| CONCACAF | 954 | -0.041 |
| AFC | 1195 | -0.039 |
| UEFA | 1313 | +0.021 |
| CONMEBOL | 997 | +0.045 |
| CAF | 831 | +0.073 |

The `confed_edge` feature carries this gap over a confederation's previous 200 such matches. When it favoured

- the first side: the first side did +0.056 against Elo (1229 matches)
- the second side: the first side did -0.078 against Elo (1499 matches)

Squad caps and ages come from the squad list of that same tournament. Most past matches have none, and stay empty.
