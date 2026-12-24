# World Cup 2026 forecast

Scrapes football results, forecasts the 2026 World Cup from data up to 10 June 2026, compares that forecast with what
happened, and shows it all in a Streamlit app that can predict any match and simulate future tournaments.

![Home page](docs/screenshots/home.jpg)
![Simulator](docs/screenshots/simulator.jpg)
![Match predictor](docs/screenshots/match.jpg)
![2026 report card](docs/screenshots/report.jpg)

## What happened in 2026

The forecast file was made in December 2026, after the tournament, by a model trained only on earlier matches. It was
compared once (`reports/report_card_2026.md`). Spain, the champion, had been the favourite at 21.2%. The model picked 59.6%
of the 90-minute results. Its log loss was 0.875 against 0.891 for a plain Elo rating, a gap too small to be sure of over
104 matches, and Elo picked more winners (63.5%).

The full story is in `docs/World-Cup-2026-project-document.pdf`.

## Set up and run (PowerShell, from this folder)

    python -m venv .venv
    .venv\Scripts\python -m pip install -e ".[dev]"

| Job | Command |
|---|---|
| Scrape | `.venv\Scripts\wc scrape` (first run: over an hour, at one page a second; it resumes if stopped) |
| Train | `.venv\Scripts\wc train` |
| Simulate | `.venv\Scripts\wc simulate` |
| Run the app | `.venv\Scripts\wc app` |

The database and trained models are included, so go straight to the app. The saved Wikipedia pages are not, so the first
scrape or refresh on a new copy downloads them again. Before scraping, put your own contact link in `config/scraper.yaml`.
A test checks that the frozen model is the file behind that forecast or, on a new copy,
that the retrained one gives the same chances to within one percentage point.

Smaller steps and extras:

    .venv\Scripts\wc crawl --max-age-days 1     # download pages, renewing those about current seasons
    .venv\Scripts\wc parse                      # saved pages to rows, with a coverage check
    .venv\Scripts\wc clean                      # rows to data/football.db, write reports/data_quality.md
    .venv\Scripts\wc features                   # describe both teams before every match, write reports/features.md
    .venv\Scripts\wc freeze                     # make the 10 June 2026 forecast (refuses to run twice)
    .venv\Scripts\wc compare                    # compare that forecast with the real results
    .venv\Scripts\wc refresh                    # fetch new results and update the live model (the app has a button for this)
    .venv\Scripts\wc scrape wc2022 --offline    # one tournament, from saved pages
    .venv\Scripts\python -m pytest              # run the tests

The app answers only on this computer. To open it on a phone on the same network, start it with
`.venv\Scripts\streamlit run app/main.py --server.address 0.0.0.0`.

## Architecture

    Wikipedia -> scraper/ -> data/ -> features/ -> models/ -> simulation/ -> app/
                 pages       SQLite   what was     chances    whole          Streamlit
                 and rows    with     known        and        tournaments
                             sources  before       goals
                                      each match

| Folder | What it does |
|---|---|
| `scraper/` | Finds, downloads and parses pages. Raw HTML is cached, so parsing never needs the site again |
| `data/` | Cleans names and scores, merges copies, builds `football.db` and its quality report |
| `features/` | Elo, form and the other inputs, using only earlier days |
| `models/` | The six models, the walk-forward comparison and the saved models |
| `simulation/` | 2026 rules, Monte Carlo engine, frozen forecast, comparison with reality |
| `pipeline/` | The background refresh that never replaces working files with broken ones |
| `app/` | The Streamlit pages, 3D scene, bracket and flags |
| `config/`, `tests/`, `reports/` | Rules and settings, automatic tests, generated reports |

Output in `data/interim`: `matches_raw.csv` and `squads_raw.csv` (every copy of every row, with its source),
`parse_report.json` (pages and fixtures that gave no result) and `coverage_report.json` (matches by year,
World Cup counts, and every score on which two pages disagree). Start pages are listed in `config/sources.yaml`.
Raw pages are kept in `data/raw`, and the log in `logs/scrape.log`.

## Sources

- **English Wikipedia** is the scraped source. Its robots.txt allows article pages, and its text is
  available under CC BY-SA. Each row keeps its `source_url`, page revision and scrape time.
- **FIFA** is used for checking by hand, not for bulk scraping. Its robots.txt allows most pages, but its
  terms limit reuse of its content and data, and restrict robots in some cases.
- Only hosts listed in `config/scraper.yaml` can be downloaded from.

## Rules the scraper follows

- robots.txt is checked first, and nothing is scraped if it cannot be read.
- Requests are at least 1.1 seconds apart, and only one scrape can run at a time.
- Failed or odd pages are listed in the report. Missing values stay empty and are never filled in.
- `home_score` is the score after any extra time. `home_score_90` is the score after 90 minutes, rebuilt from
  goal minutes for extra-time matches and left empty if those goals do not add up.

## How the data is cleaned

`wc clean` only reads the raw files, so it can be run again at any time. Rules live in `config/teams.yaml`,
`config/places.yaml` and `data/clean.py`.

- **Names**: every spelling maps to one team. The Soviet Union, Yugoslavia, Czechoslovakia, East Germany and
  others stay separate teams. West Germany is Germany, and Serbia continues FR Yugoslavia, as FIFA counts them.
- **Copies**: the same two teams on the same day are one match. Different dates are joined only when no page
  lists both dates.
- **Scores**: each page has one vote. The majority wins, then the tournament's own page. If that does not settle
  it, the score stays empty.
- **Trust**: a team page is compared with its opponents' pages. A decade in which under half of its matches can be
  confirmed is not used.
- **Venue side**: taken from the country or city of the venue. It is "unknown" when the pages do not say.
- **`usable`** marks matches with a settled score and no contradiction. Awarded and unplayed matches are not stored
  as results.
- **`result_90`** is the result after 90 minutes. A match that went to extra time counts as a draw.

## How the features avoid seeing the future

`wc features` walks through the matches day by day. It describes every match of a day first, and only then adds
that day's results. A test changes every result from a cut-off date onwards and checks that no earlier feature,
nor any feature of that same day, moves.

- **Elo** weights matches by competition and goal margin. A shoot-out counts as a draw. Three settings were picked
  on 1990 to 2013 matches (`reports/elo_tuning.md`).
- **Form** covers the last 5 and 10 matches. `attack10` and `defence10` compare goals with what each opponent
  usually allowed and scored at that time.
- **`confed_edge`** measures how a confederation has done against Elo's expectation in its previous 200 matches
  with other confederations.
- **Squad age and caps** are used only for the finals that squad was named for, and are empty elsewhere.

## How the models are trained and compared

- The target is home win, draw or away win after 90 minutes.
- Settings are tuned on 2014 to 2019 and models are compared on 2020 to 10 June 2026. Each forecast comes from a
  model trained only on earlier matches.
- Two files are saved in `models/saved`: `frozen` (matches up to 10 June 2026, for the World Cup report card) and
  `live` (all matches, for forecasts today). `results.json` holds every score.
- At a neutral venue the forecast is the average of both team orders, so listing a team first gives no advantage.
- The Poisson / Dixon-Coles model is always saved too, because the simulator needs scorelines.

## How the tournament is simulated

- `config/worldcup2026.json` holds the groups, fixtures, venues, bracket and all 495 third-place combinations,
  read from the saved pages by `python -m simulation.extract`.
- Each run draws a scoreline for every match. Level knockout matches go to extra time, then penalties.
- Groups are ranked by points, then head-to-head points, goal difference and goals, then overall goal difference
  and goals, then the FIFA ranking. Cards are not simulated.
- `wc freeze` refuses to overwrite `forecasts/wc2026_frozen_2026-06-10.json`.

## Model results, 2020 to 10 June 2026

5,902 matches, each forecast by a model trained only on earlier ones. Lower log loss is better.

| Model | Log loss | Correct | Calibration error |
|---|---|---|---|
| Poisson / Dixon-Coles | 0.8613 | 60.1% | 0.018 |
| Logistic regression | 0.8613 | 60.0% | 0.015 |
| Gradient boosting | 0.8661 | 60.1% | 0.014 |
| Random Forest | 0.8693 | 59.9% | 0.012 |
| Elo only | 0.8694 | 59.7% | 0.017 |
| Class frequencies | 1.0545 | 46.9% | 0.013 |

Logistic regression and Poisson are level on log loss, and the rule set in advance picks the better calibrated one. On World
Cup and continental finals alone (539 matches) logistic regression was about level with plain Elo. More in `reports/models.md`.

## The app and the data refresh

- Pages are in `app/views`. The light or dark look follows the system, and can be changed in the menu at the top right.
- The 3D scene is `app/frontend/stage.src.js`, bundled with three.js into `stage.js` by
  `npx esbuild stage.src.js --bundle --minify --format=esm --charset=ascii --outfile=stage.js`. Without WebGL the same numbers
  are shown with still flags.
- `python -m app.make_flags <flag-icons folder>` redraws the flags. Former countries and Chinese Taipei show initials.
- A refresh builds everything in `data/refresh/work` and replaces the working files only if every check passes. Progress is in
  `data/refresh/status.json`, the log in `logs/refresh.log`, and the replaced files in `data/refresh/previous`. It never
  touches the frozen model or forecast.

## Limits

- Injuries, line-ups and betting odds are not in the data.
- Team strength stays fixed within a simulated tournament, so favourites probably look slightly too strong.
- SHAP values show what the model used, not what causes a win.
- Coverage is thinner for older matches and for Africa (`reports/data_quality.md`).

Flags: flag-icons (MIT). Font: Archivo (OFL). 3D: three.js (MIT). Match data: Wikipedia (CC BY-SA 4.0).
