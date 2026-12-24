# 2026 World Cup forecast, frozen at 10 June 2026

Made by `wc freeze` with 50,000 simulated tournaments. Model: Logistic regression, trained on 29,370 matches up to 2026-06-10.

**This was made after the tournament, on 2026-12-24, using only data up to 2026-06-10.** No 2026 World Cup result was used. The comparison is in `report_card_2026.md`.

## Chance of reaching each round

| Team | Group | Round of 32 | Round of 16 | Quarter-finals | Semi-finals | Final | Champion |
|---|---|---|---|---|---|---|---|
| Spain | H | 99.3% | 72.2% | 54.6% | 42.7% | 31.0% | 21.2% |
| Argentina | J | 97.1% | 67.2% | 51.8% | 37.4% | 25.6% | 16.3% |
| Brazil | C | 97.2% | 69.3% | 46.9% | 30.7% | 17.3% | 9.6% |
| Colombia | K | 92.8% | 64.7% | 37.4% | 21.0% | 12.1% | 6.2% |
| France | I | 91.7% | 62.0% | 38.4% | 23.1% | 11.8% | 6.2% |
| England | L | 96.5% | 62.8% | 36.4% | 20.7% | 11.1% | 5.6% |
| Ecuador | E | 96.0% | 57.6% | 30.6% | 16.9% | 8.0% | 3.5% |
| Belgium | G | 95.9% | 63.7% | 34.6% | 14.8% | 7.4% | 3.1% |
| Morocco | C | 91.4% | 53.5% | 31.7% | 17.0% | 7.2% | 3.1% |
| Senegal | I | 86.5% | 51.9% | 28.6% | 15.0% | 7.0% | 3.0% |
| Portugal | K | 87.0% | 53.8% | 26.6% | 13.5% | 6.7% | 2.9% |
| Switzerland | B | 96.3% | 61.2% | 30.3% | 13.3% | 5.7% | 2.3% |
| Netherlands | F | 88.3% | 42.2% | 25.2% | 12.9% | 5.2% | 2.2% |
| Norway | I | 82.0% | 45.4% | 23.4% | 11.3% | 4.8% | 1.9% |
| Germany | E | 92.8% | 48.7% | 22.7% | 11.1% | 4.5% | 1.7% |
| Algeria | J | 80.6% | 34.1% | 18.4% | 8.7% | 3.9% | 1.5% |
| Mexico | A | 96.0% | 61.9% | 32.4% | 12.2% | 4.2% | 1.4% |
| Uruguay | H | 87.9% | 34.5% | 18.0% | 8.5% | 3.6% | 1.3% |
| Japan | F | 84.0% | 35.6% | 19.2% | 9.0% | 3.4% | 1.2% |
| Croatia | L | 86.3% | 40.5% | 15.7% | 6.7% | 2.7% | 0.9% |
| Egypt | G | 89.4% | 46.6% | 19.1% | 6.4% | 2.5% | 0.8% |
| United States | D | 72.3% | 38.6% | 16.3% | 5.8% | 2.2% | 0.7% |
| Turkey | D | 71.8% | 37.5% | 15.3% | 5.4% | 2.0% | 0.6% |
| Iran | G | 86.6% | 42.3% | 15.9% | 5.1% | 1.7% | 0.5% |
| Australia | D | 64.0% | 30.2% | 11.2% | 3.6% | 1.1% | 0.4% |
| Ivory Coast | E | 83.5% | 34.0% | 12.3% | 4.3% | 1.2% | 0.4% |
| Paraguay | D | 63.9% | 29.9% | 11.0% | 3.5% | 1.2% | 0.3% |
| Canada | B | 94.0% | 48.3% | 17.6% | 4.5% | 1.2% | 0.3% |
| Austria | J | 55.3% | 18.3% | 7.2% | 2.4% | 0.8% | 0.2% |
| South Korea | A | 71.3% | 30.7% | 9.7% | 2.6% | 0.6% | 0.1% |
| Tunisia | F | 59.1% | 16.2% | 5.7% | 1.8% | 0.4% | 0.1% |
| Scotland | C | 60.9% | 21.1% | 7.6% | 2.3% | 0.5% | 0.1% |
| DR Congo | K | 45.4% | 15.5% | 4.0% | 1.1% | 0.3% | <0.1% |
| Uzbekistan | K | 39.4% | 12.5% | 3.1% | 0.8% | 0.2% | <0.1% |
| Czech Republic | A | 56.4% | 19.7% | 5.2% | 1.1% | 0.2% | <0.1% |
| Panama | L | 48.4% | 11.8% | 2.7% | 0.6% | 0.1% | <0.1% |
| Sweden | F | 37.9% | 7.4% | 2.1% | 0.5% | 0.1% | <0.1% |
| Jordan | J | 29.2% | 6.6% | 1.9% | 0.4% | <0.1% | <0.1% |
| South Africa | A | 41.6% | 11.3% | 2.3% | 0.4% | <0.1% | <0.1% |
| Bosnia and Herzegovina | B | 48.2% | 12.2% | 2.2% | 0.3% | <0.1% | <0.1% |
| Iraq | I | 14.0% | 2.7% | 0.6% | 0.1% | <0.1% | <0.1% |
| Cape Verde | H | 37.0% | 7.1% | 1.6% | 0.3% | <0.1% | <0.1% |
| Ghana | L | 31.7% | 5.8% | 0.9% | 0.1% | <0.1% | <0.1% |
| Qatar | B | 20.7% | 3.4% | 0.4% | <0.1% | <0.1% | 0.0% |
| Haiti | C | 14.0% | 2.3% | 0.3% | <0.1% | <0.1% | 0.0% |
| Curaçao | E | 5.5% | 0.4% | <0.1% | <0.1% | 0.0% | 0.0% |
| New Zealand | G | 5.5% | 0.5% | <0.1% | <0.1% | <0.1% | 0.0% |
| Saudi Arabia | H | 27.2% | 4.4% | 0.9% | 0.1% | <0.1% | 0.0% |

## Groups

| Group | Team | 1st | 2nd | 3rd | 4th | Through as a third |
|---|---|---|---|---|---|---|
| A | Mexico | 66.9% | 22.1% | 8.3% | 2.7% | 7.0% |
| A | South Korea | 17.5% | 34.4% | 28.6% | 19.4% | 19.4% |
| A | Czech Republic | 9.8% | 25.6% | 33.2% | 31.5% | 21.1% |
| A | South Africa | 5.8% | 17.9% | 29.9% | 46.4% | 17.8% |
| B | Switzerland | 53.5% | 35.1% | 9.4% | 2.0% | 7.7% |
| B | Canada | 40.5% | 43.1% | 13.0% | 3.4% | 10.4% |
| B | Bosnia and Herzegovina | 4.5% | 15.3% | 48.7% | 31.5% | 28.3% |
| B | Qatar | 1.5% | 6.4% | 28.8% | 63.2% | 12.8% |
| C | Brazil | 59.3% | 29.5% | 9.7% | 1.5% | 8.4% |
| C | Morocco | 32.2% | 44.2% | 19.2% | 4.3% | 15.0% |
| C | Scotland | 7.5% | 21.6% | 50.7% | 20.2% | 31.8% |
| C | Haiti | 0.9% | 4.7% | 20.4% | 74.0% | 8.4% |
| D | United States | 28.9% | 26.2% | 23.8% | 21.1% | 17.2% |
| D | Turkey | 28.2% | 26.0% | 23.8% | 22.0% | 17.5% |
| D | Paraguay | 21.5% | 23.6% | 26.3% | 28.6% | 18.8% |
| D | Australia | 21.3% | 24.2% | 26.2% | 28.3% | 18.5% |
| E | Ecuador | 47.4% | 32.2% | 18.8% | 1.6% | 16.4% |
| E | Germany | 34.0% | 36.0% | 26.9% | 3.1% | 22.8% |
| E | Ivory Coast | 18.3% | 30.2% | 45.2% | 6.3% | 35.1% |
| E | Curaçao | 0.3% | 1.6% | 9.2% | 88.9% | 3.7% |
| F | Netherlands | 45.1% | 29.9% | 17.0% | 8.1% | 13.3% |
| F | Japan | 34.7% | 32.9% | 21.3% | 11.1% | 16.3% |
| F | Tunisia | 13.7% | 22.8% | 33.4% | 30.0% | 22.5% |
| F | Sweden | 6.5% | 14.4% | 28.4% | 50.8% | 17.1% |
| G | Belgium | 50.0% | 30.0% | 18.1% | 1.8% | 15.8% |
| G | Egypt | 27.3% | 35.2% | 33.3% | 4.2% | 27.0% |
| G | Iran | 22.4% | 33.0% | 39.4% | 5.2% | 31.1% |
| G | New Zealand | 0.3% | 1.8% | 9.2% | 88.8% | 3.4% |
| H | Spain | 78.9% | 17.9% | 2.8% | 0.4% | 2.5% |
| H | Uruguay | 17.7% | 57.3% | 18.7% | 6.3% | 13.0% |
| H | Cape Verde | 2.1% | 14.5% | 42.5% | 40.9% | 20.4% |
| H | Saudi Arabia | 1.3% | 10.4% | 36.0% | 52.3% | 15.5% |
| I | France | 43.0% | 31.3% | 21.0% | 4.7% | 17.4% |
| I | Senegal | 31.5% | 32.5% | 28.7% | 7.3% | 22.4% |
| I | Norway | 24.2% | 31.5% | 34.5% | 9.8% | 26.4% |
| I | Iraq | 1.3% | 4.6% | 15.7% | 78.3% | 8.0% |
| J | Argentina | 68.5% | 22.4% | 7.1% | 2.0% | 6.2% |
| J | Algeria | 20.8% | 42.0% | 25.6% | 11.7% | 17.9% |
| J | Austria | 7.7% | 23.7% | 39.3% | 29.4% | 23.9% |
| J | Jordan | 3.0% | 12.0% | 28.0% | 57.0% | 14.2% |
| K | Colombia | 51.6% | 30.7% | 12.9% | 4.8% | 10.5% |
| K | Portugal | 35.6% | 36.7% | 19.0% | 8.7% | 14.6% |
| K | DR Congo | 7.1% | 17.8% | 35.1% | 40.0% | 20.5% |
| K | Uzbekistan | 5.7% | 14.8% | 33.0% | 46.5% | 18.9% |
| L | England | 62.8% | 26.5% | 8.5% | 2.3% | 7.3% |
| L | Croatia | 27.8% | 43.1% | 20.7% | 8.5% | 15.4% |
| L | Panama | 6.1% | 18.8% | 39.9% | 35.2% | 23.5% |
| L | Ghana | 3.3% | 11.6% | 30.9% | 54.1% | 16.8% |

## Assumptions

- Team strength is what was known on 10 June and does not change during a simulated tournament. Real strength is uncertain, so the favourites' chances are probably a little too high.
- Extra time is played at 21% of the expected 90-minute goals, measured on 419 real matches before the cutoff.
- Shoot-outs lean slightly to the higher-rated side, which won 54% of 477 real ones.
- Mexico, Canada and the United States get home advantage only in matches in their own country.
- Yellow and red cards are not simulated. Teams still level after goals are separated by the June 2026 FIFA ranking.
- Rest days are treated as equal for both sides.
- The saved pages do not number the knockout venues, so the played bracket was used to tell which venue belongs to which match number. That schedule was public before the tournament.
