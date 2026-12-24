# Data quality report

Made by `wc clean`. Every number below is read from `data/football.db`.

- Matches: **45,541** from 1872-11-30 to 2026-12-13. Usable for modelling: **45,175**.
- Rows in the database: teams 237, matches 45,541, match_sources 97,029, players 27,724, squads 46,839, scrape_log 2,252, left_out 1,871.

## Checks that must be zero

| Check | Found |
|---|---|
| same match twice (same teams and day) | 0 |
| negative scores | 0 |
| score after 90 minutes higher than the final score | 0 |
| level shoot-outs | 0 |
| matches after the scrape | 0 |
| missing dates | 0 |
| matches without a source link | 0 |
| former teams playing after they ended | 0 |

## Where each score comes from

| Status | Matches | Since 1990 |
|---|---|---|
| agreed | 32180 | 22549 |
| single_source | 13038 | 7382 |
| order_unknown | 185 | 48 |
| disputed | 83 | 25 |
| majority | 40 | 28 |
| tournament_page | 15 | 10 |

`agreed`: two or more pages give the same score. `single_source`: one page only. `majority` and `tournament_page`:
pages differed and the rule settled it. `disputed` and `order_unknown`: not settled, so the score is empty.
102 more matches are flagged and not used: the page is contradicted by a better confirmed match that day, or by the World Cup's own page.

## Rows left out

| Reason | Rows |
|---|---|
| a side is not a senior national team | 1141 |
| no date on the page | 493 |
| page disagrees with most other pages in that decade | 120 |
| marked unofficial | 110 |
| under-23 event | 4 |
| both sides are the same country | 3 |

Page decades not used because most of their matches are missing from the opponents' pages:
- https://en.wikipedia.org/wiki/Costa_Rica_national_football_team_results (1990s): 14 of 83 confirmed

Lists that print goals in an unclear order (used only for draws and dates):
- https://en.wikipedia.org/wiki/Armenia_national_football_team_results_(1992%E2%80%931999)
- https://en.wikipedia.org/wiki/Belgium_national_football_team_results
- https://en.wikipedia.org/wiki/Belize_national_football_team_results
- https://en.wikipedia.org/wiki/Irish_Free_State_national_football_team_results
- https://en.wikipedia.org/wiki/Mexico_national_football_team_results
- https://en.wikipedia.org/wiki/Netherlands_national_football_team_results
- https://en.wikipedia.org/wiki/Netherlands_national_football_team_results_(1920%E2%80%931939)
- https://en.wikipedia.org/wiki/Palestine_national_football_team_results
- https://en.wikipedia.org/wiki/Republic_of_Ireland_national_football_team_results

## Matches per tournament

191 of 199 tournaments have exactly the number of matches their own article states. The others:

| Tournament | Stated | Found | Listed there but not played normally |
|---|---|---|---|
| 1922 South American Championship | 11 | 10 | 1922-10-18 Paraguay 0–2 (abandoned) Argentina |
| 1953 South American Championship | 22 | 20 | 1953-03-08 Peru 2–2 (awarded) Paraguay; 1953-03-28 Chile 2–2 (awarded) Bolivia |
| 1978 African Cup of Nations | 16 | 15 | 1978-03-16 Nigeria 2–0 (Awarded) Tunisia; None Mali w/o Niger; None Uganda w/o Tanzania; None Zambia w/o Sudan |
| 2017 CONCACAF Gold Cup | 25 | 24 | 2017-07-11 Honduras 3–0 Awarded French Guiana; 2017-07-11 Honduras 3–0 Awarded French Guiana |
| 2019–20 CONCACAF Nations League | 106 | 105 | 2019-09-05 French Guiana 3–0 Awarded Belize; 2018-09-06 Guyana 3–0 Awarded Barbados |
| 2023–24 CONCACAF Nations League | 93 | 101 | 2023-11-19 Bahamas Cancelled Guyana |
| 2024–25 CONCACAF Nations League | 110 | 102 |  |
| 2024–25 UEFA Nations League | 188 | 187 | 2024-11-15 Romania 3–0 Awarded Kosovo |

Qualifying matches listed on the same page as the finals were separated for: 1967 South American Championship (4), 1960 European Nations' Cup (22), UEFA Euro 1972 (9), UEFA Euro 1976 (8), UEFA Euro 1968 (8), 1964 European Nations' Cup (25), 1965 CONCACAF Championship (3), 2002 CONCACAF Gold Cup (2), 2000 CONCACAF Gold Cup (6), 1998 CONCACAF Gold Cup (1), 1963 CONCACAF Championship (2).
129 matches that only team pages call continental finals are not on the finals pages, so they are filed as qualifying.

## Coverage by confederation since 1990

A match between two confederations counts once for each side.

| Confederation | Teams | Appearances | % on 2+ pages | % venue side known | % usable |
|---|---|---|---|---|---|
| UEFA | 59 | 19220 | 95.4 | 99.8 | 99.9 |
| AFC | 47 | 14203 | 80.1 | 98.4 | 99.6 |
| CAF | 56 | 12277 | 45.9 | 97.7 | 99.8 |
| CONCACAF | 41 | 8591 | 63.1 | 98.9 | 98.8 |
| CONMEBOL | 10 | 4303 | 89.1 | 99.3 | 99.7 |
| OFC | 13 | 1464 | 83.3 | 99.9 | 99.7 |
|  | 5 | 26 | 7.7 | 96.2 | 100.0 |

## Coverage by decade

| Decade | Matches | Usable | UEFA | CAF | AFC | CONCACAF | CONMEBOL | OFC |
|---|---|---|---|---|---|---|---|---|
| 1870s | 13 | 13 | 26 | 0 | 0 | 0 | 0 | 0 |
| 1880s | 53 | 53 | 106 | 0 | 0 | 0 | 0 | 0 |
| 1890s | 61 | 61 | 122 | 0 | 0 | 0 | 0 | 0 |
| 1900s | 137 | 132 | 244 | 1 | 0 | 2 | 27 | 0 |
| 1910s | 314 | 304 | 432 | 0 | 20 | 4 | 172 | 0 |
| 1920s | 811 | 782 | 1198 | 15 | 60 | 97 | 242 | 10 |
| 1930s | 1024 | 985 | 1611 | 5 | 44 | 202 | 180 | 6 |
| 1940s | 689 | 672 | 717 | 15 | 68 | 228 | 342 | 8 |
| 1950s | 1513 | 1490 | 1595 | 105 | 562 | 262 | 466 | 36 |
| 1960s | 2594 | 2554 | 1970 | 634 | 1298 | 620 | 574 | 91 |
| 1970s | 3780 | 3723 | 2390 | 1153 | 2563 | 599 | 670 | 181 |
| 1980s | 4510 | 4471 | 2923 | 1512 | 2611 | 854 | 806 | 305 |
| 1990s | 6051 | 6022 | 4204 | 2154 | 2635 | 1681 | 1062 | 352 |
| 2000s | 8494 | 8463 | 5421 | 3317 | 4301 | 2289 | 1256 | 399 |
| 2010s | 9019 | 8983 | 5429 | 3803 | 4560 | 2606 | 1217 | 416 |
| 2020s | 6478 | 6467 | 4166 | 3003 | 2707 | 2015 | 768 | 297 |

## Coverage by year since 1990

| Year | Matches | Usable | UEFA | CAF | AFC | CONCACAF | CONMEBOL | OFC |
|---|---|---|---|---|---|---|---|---|
| 1990 | 395 | 392 | 328 | 164 | 127 | 103 | 46 | 22 |
| 1991 | 381 | 378 | 294 | 141 | 82 | 113 | 98 | 30 |
| 1992 | 533 | 531 | 371 | 194 | 213 | 216 | 32 | 40 |
| 1993 | 705 | 703 | 350 | 249 | 417 | 187 | 168 | 39 |
| 1994 | 539 | 535 | 466 | 200 | 186 | 104 | 82 | 40 |
| 1995 | 576 | 571 | 440 | 222 | 163 | 145 | 125 | 53 |
| 1996 | 748 | 746 | 476 | 229 | 384 | 266 | 119 | 22 |
| 1997 | 819 | 815 | 477 | 291 | 464 | 194 | 176 | 36 |
| 1998 | 682 | 681 | 497 | 255 | 335 | 144 | 73 | 58 |
| 1999 | 673 | 670 | 505 | 209 | 264 | 209 | 143 | 12 |
| 2000 | 978 | 972 | 524 | 433 | 474 | 316 | 142 | 67 |
| 2001 | 888 | 882 | 540 | 334 | 476 | 237 | 147 | 42 |
| 2002 | 709 | 706 | 490 | 307 | 312 | 184 | 76 | 49 |
| 2003 | 832 | 830 | 529 | 367 | 419 | 166 | 129 | 51 |
| 2004 | 990 | 988 | 592 | 307 | 547 | 318 | 143 | 73 |
| 2005 | 716 | 712 | 543 | 261 | 290 | 207 | 126 | 5 |
| 2006 | 717 | 716 | 514 | 288 | 386 | 154 | 84 | 8 |
| 2007 | 863 | 858 | 586 | 313 | 417 | 180 | 162 | 67 |
| 2008 | 998 | 997 | 557 | 420 | 546 | 326 | 123 | 23 |
| 2009 | 803 | 802 | 546 | 287 | 434 | 201 | 124 | 14 |
| 2010 | 776 | 769 | 520 | 294 | 412 | 204 | 107 | 15 |
| 2011 | 1019 | 1015 | 537 | 354 | 539 | 344 | 170 | 92 |
| 2012 | 908 | 902 | 532 | 409 | 461 | 247 | 104 | 60 |
| 2013 | 877 | 875 | 571 | 367 | 450 | 222 | 127 | 17 |
| 2014 | 829 | 824 | 519 | 371 | 421 | 231 | 109 | 7 |
| 2015 | 942 | 939 | 472 | 450 | 505 | 304 | 129 | 23 |
| 2016 | 881 | 879 | 593 | 345 | 413 | 221 | 135 | 55 |
| 2017 | 849 | 845 | 513 | 408 | 380 | 225 | 104 | 68 |
| 2018 | 845 | 844 | 607 | 318 | 437 | 211 | 99 | 18 |
| 2019 | 1093 | 1091 | 565 | 487 | 542 | 397 | 133 | 61 |
| 2020 | 350 | 350 | 432 | 141 | 50 | 37 | 40 | 0 |
| 2021 | 1102 | 1102 | 772 | 492 | 441 | 333 | 163 | 3 |
| 2022 | 940 | 939 | 582 | 436 | 390 | 315 | 113 | 44 |
| 2023 | 997 | 996 | 554 | 393 | 446 | 415 | 103 | 83 |
| 2024 | 1241 | 1238 | 648 | 621 | 599 | 382 | 140 | 92 |
| 2025 | 969 | 965 | 552 | 536 | 415 | 310 | 98 | 27 |
| 2026 | 879 | 877 | 626 | 384 | 366 | 223 | 111 | 48 |

## Competition classes

| Class | Matches | Since 1990 |
|---|---|---|
| friendly | 14283 | 9036 |
| other_tournament | 9434 | 4705 |
| world_cup_qualifier | 8780 | 6964 |
| continental_qualifier | 6648 | 4908 |
| continental | 3249 | 2175 |
| nations_league | 1344 | 1344 |
| world_cup | 1069 | 656 |
| unknown | 594 | 114 |
| intercontinental | 140 | 140 |

## Squads

46,839 entries. Missing: age 5.8%, caps 30.2%, goals 61.3%, club 1.6%. Missing values stay empty.
Fixed while loading: incomplete or impossible birth date, not used (10), birth date does not fit the tournament (3), player listed twice in one squad (3).

## Very high scores, kept because the pages show them

| Date | Home | Away | Home goals | Away goals |
|---|---|---|---|---|
| 1971-09-13 | Cook Islands | Tahiti | 0 | 30 |
| 1979-08-30 | Fiji | Kiribati | 24 | 0 |
| 1987-12-15 | American Samoa | Papua New Guinea | 0 | 20 |
| 2000-02-14 | Kuwait | Bhutan | 20 | 0 |
| 2001-04-09 | Tonga | Australia | 0 | 22 |
| 2001-04-11 | Australia | American Samoa | 31 | 0 |
| 2005-03-11 | Guam | North Korea | 0 | 21 |
