CREATE TABLE teams (
  team_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, confederation TEXT,
  former INTEGER NOT NULL DEFAULT 0, last_year INTEGER, successors TEXT);
CREATE TABLE team_names (raw_name TEXT NOT NULL, team_id INTEGER NOT NULL REFERENCES teams, rows INTEGER NOT NULL,
  PRIMARY KEY (raw_name, team_id));
CREATE TABLE matches (
  match_id INTEGER PRIMARY KEY, date TEXT NOT NULL,
  home_id INTEGER NOT NULL REFERENCES teams, away_id INTEGER NOT NULL REFERENCES teams,
  home_score INTEGER, away_score INTEGER, home_score_90 INTEGER, away_score_90 INTEGER,
  extra_time INTEGER NOT NULL, home_pens INTEGER, away_pens INTEGER,
  result_90 TEXT CHECK (result_90 IN ('H', 'D', 'A')), result_90_basis TEXT,
  competition TEXT, competition_class TEXT NOT NULL, stage TEXT, venue TEXT,
  host_side TEXT NOT NULL CHECK (host_side IN ('home', 'away', 'neutral', 'unknown')),
  neutral INTEGER, score_status TEXT NOT NULL, pages INTEGER NOT NULL, other_dates TEXT, flag TEXT,
  usable INTEGER NOT NULL,
  CHECK (home_id <> away_id), CHECK ((home_score IS NULL) = (away_score IS NULL)),
  CHECK (home_score IS NOT NULL OR score_status IN ('disputed', 'order_unknown')));
CREATE INDEX matches_date ON matches (date);
CREATE TABLE match_sources (
  match_id INTEGER NOT NULL REFERENCES matches, source_url TEXT NOT NULL, source_revision TEXT, scraped_at TEXT NOT NULL,
  date_on_page TEXT, home_on_page TEXT, away_on_page TEXT, score_on_page TEXT);
CREATE INDEX sources_match ON match_sources (match_id);
CREATE TABLE players (player_id INTEGER PRIMARY KEY, name TEXT NOT NULL, date_of_birth TEXT);
CREATE TABLE squads (
  competition TEXT NOT NULL, team_id INTEGER NOT NULL REFERENCES teams, player_id INTEGER NOT NULL REFERENCES players,
  starts TEXT, shirt_number INTEGER, position TEXT, caps INTEGER, goals INTEGER, club TEXT, age REAL,
  source_url TEXT NOT NULL, source_revision TEXT, scraped_at TEXT NOT NULL,
  PRIMARY KEY (competition, team_id, player_id));
CREATE TABLE scrape_log (url TEXT PRIMARY KEY, kind TEXT, competition TEXT, revision_id TEXT, scraped_at TEXT NOT NULL,
  sha256 TEXT NOT NULL);
CREATE TABLE left_out (reason TEXT NOT NULL, date TEXT, home TEXT, away TEXT, score TEXT, competition TEXT, source_url TEXT NOT NULL);
