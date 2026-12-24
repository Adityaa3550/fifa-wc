# 2026 World Cup report card

Made by `wc compare` from `wc2026_frozen_2026-06-10.json` (made 2026-12-24T12:20:36+00:00, never changed since).
Forecasts are for the result after 90 minutes, with what was known on 10 June. Nothing was retuned.

## All matches (104 matches)

| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |
|---|---|---|---|---|---|---|
| Poisson / Dixon-Coles | 0.8713 | 0.5162 | 0.1562 | 61.5% | 0.481 | 0.115 |
| Logistic regression | 0.8755 | 0.5206 | 0.1572 | 59.6% | 0.471 | 0.114 |
| Elo only | 0.8906 | 0.5340 | 0.1644 | 63.5% | 0.495 | 0.086 |
| Class frequencies | 1.0825 | 0.6556 | 0.2267 | 43.3% | 0.220 | 0.033 |

## Group stage (72 matches)

| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |
|---|---|---|---|---|---|---|
| Poisson / Dixon-Coles | 0.8614 | 0.5126 | 0.1540 | 61.1% | 0.480 | 0.130 |
| Logistic regression | 0.8695 | 0.5197 | 0.1564 | 61.1% | 0.480 | 0.133 |
| Elo only | 0.9052 | 0.5456 | 0.1692 | 62.5% | 0.486 | 0.114 |
| Class frequencies | 1.0679 | 0.6449 | 0.2216 | 45.8% | 0.239 | 0.033 |

## Knockout stage (32 matches)

| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |
|---|---|---|---|---|---|---|
| Poisson / Dixon-Coles | 0.8934 | 0.5244 | 0.1613 | 62.5% | 0.485 | 0.128 |
| Logistic regression | 0.8890 | 0.5226 | 0.1589 | 56.2% | 0.460 | 0.144 |
| Elo only | 0.8578 | 0.5079 | 0.1535 | 65.6% | 0.515 | 0.148 |
| Class frequencies | 1.1153 | 0.6797 | 0.2381 | 37.5% | 0.182 | 0.071 |

## Against Elo

Difference in log loss with a 95% interval. Below zero is better than Elo.

| Model | Difference | 95% interval |
|---|---|---|
| Logistic regression | -0.0152 | -0.0608 to +0.0349 |
| Poisson / Dixon-Coles | -0.0194 | -0.0740 to +0.0394 |
| Class frequencies | +0.1918 | +0.1077 to +0.2668 |

## Rounds

How many of the teams rated most likely to reach each round did reach it.

| Round | Places | Right | Brier | Brier with no skill |
|---|---|---|---|---|
| Round of 32 | 32 | 25 | 0.149 | 0.222 |
| Round of 16 | 16 | 13 | 0.118 | 0.222 |
| Quarter-finals | 8 | 5 | 0.091 | 0.139 |
| Semi-finals | 4 | 3 | 0.048 | 0.076 |
| Final | 2 | 2 | 0.024 | 0.040 |
| Champion | 1 | 1 | 0.014 | 0.020 |

Champion: **Spain**, given 21.2% before the tournament (number 1 in the forecast).
Draws after 90 minutes: 29, forecast 26.0. A draw was the single most likely result in 3 matches.

## Most surprising matches

| Match | Date | Chance given to this 90-minute result |
|---|---|---|
| Ecuador 0-0 Curaçao | 2026-06-20 | 10.5% |
| Spain 0-0 Cape Verde | 2026-06-15 | 11.0% |
| Argentina 3-2 Cape Verde after extra time | 2026-07-03 | 12.0% |
| Qatar 1-1 Switzerland | 2026-06-13 | 14.1% |
| England 0-0 Ghana | 2026-06-23 | 14.8% |
| Iran 2-2 New Zealand | 2026-06-15 | 16.3% |
| Saudi Arabia 1-1 Uruguay | 2026-06-15 | 19.8% |
| Uruguay 2-2 Cape Verde | 2026-06-21 | 21.1% |
| Ivory Coast 1-0 Ecuador | 2026-06-14 | 21.3% |
| Brazil 1-2 Norway | 2026-07-05 | 22.9% |
| Portugal 1-1 DR Congo | 2026-06-17 | 23.6% |
| South Africa 1-0 South Korea | 2026-06-24 | 23.8% |

## Teams rated too high

| Team | Got to | Chance of getting that far (or of going out in the group) | Rounds expected | Rounds reached |
|---|---|---|---|---|
| Uruguay | Group stage | 12.1% | 1.5 | 0 |
| Iran | Group stage | 13.4% | 1.5 | 0 |
| Turkey | Group stage | 28.2% | 1.3 | 0 |
| South Korea | Group stage | 28.7% | 1.2 | 0 |
| Ecuador | Round of 32 | 96.0% | 2.1 | 1 |
| Scotland | Group stage | 39.1% | 0.9 | 0 |
| Senegal | Round of 32 | 86.5% | 1.9 | 1 |
| Tunisia | Group stage | 40.9% | 0.8 | 0 |

## Teams rated too low

| Team | Got to | Chance of getting that far (or of going out in the group) | Rounds expected | Rounds reached |
|---|---|---|---|---|
| Spain | Champion | 21.2% | 3.2 | 6 |
| Argentina | Final | 25.6% | 3.0 | 5 |
| England | Semi-finals | 20.7% | 2.3 | 4 |
| France | Semi-finals | 23.1% | 2.3 | 4 |
| Norway | Quarter-finals | 23.4% | 1.7 | 3 |
| Morocco | Quarter-finals | 31.7% | 2.0 | 3 |
| Switzerland | Quarter-finals | 30.3% | 2.1 | 3 |
| Paraguay | Round of 16 | 29.9% | 1.1 | 2 |
