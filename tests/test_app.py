"""The refresh must never lose working data, and every page must open."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app import core
from pipeline import refresh

ROOT = Path(__file__).resolve().parent.parent
ready = pytest.mark.skipif(not all((ROOT / p).exists() for p in ("data/football.db", "data/features.csv", "models/saved/live.joblib", "models/saved/frozen.joblib")),
                           reason="needs the built database and models")


def _tree(root, text, names=("a.txt", "b.txt")):
    for n in names:
        (root / n).parent.mkdir(parents=True, exist_ok=True)
        (root / n).write_text(text)


def test_swap_moves_everything(tmp_path):
    _tree(tmp_path / "live", "old")
    _tree(tmp_path / "work", "new")
    refresh.swap_in(tmp_path / "work", tmp_path / "live", ["a.txt", "b.txt"])
    assert [(tmp_path / "live" / n).read_text() for n in ("a.txt", "b.txt")] == ["new", "new"]


def test_a_failed_swap_puts_the_old_files_back(tmp_path):
    _tree(tmp_path / "live", "old")
    _tree(tmp_path / "work", "new", ["a.txt"])                 # b.txt was never built
    with pytest.raises(OSError):
        refresh.swap_in(tmp_path / "work", tmp_path / "live", ["a.txt", "b.txt"])
    assert [(tmp_path / "live" / n).read_text() for n in ("a.txt", "b.txt")] == ["old", "old"]


def test_a_failed_refresh_changes_nothing_and_says_why(tmp_path, monkeypatch):
    for d in ("data/raw", "logs"):
        (tmp_path / d).mkdir(parents=True)
    _tree(tmp_path / "data", "old", ["football.db"])

    def broken(*_):
        raise refresh.Refused("the new database has less than the old one")
    monkeypatch.setattr(refresh, "_steps", broken)
    assert refresh.refresh(tmp_path) == 1
    status = refresh.read_status(tmp_path)
    assert status["state"] == "failed" and "less than the old one" in status["message"]
    assert (tmp_path / "data/football.db").read_text() == "old"


def test_a_refresh_that_died_is_reported(tmp_path):
    path = refresh.status_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"state": "running", "beat": 0}))
    assert refresh.read_status(tmp_path)["state"] == "failed"
    assert refresh.read_status(tmp_path / "nothing")["state"] == "never"


@ready
def test_the_frozen_model_is_the_one_behind_the_forecast():
    """The same file, or on a fresh copy a retrained one that gives the same chances."""
    from simulation.freeze import prepare
    from simulation.freeze import NAME, fingerprint
    forecast = json.loads((ROOT / "forecasts" / NAME).read_text(encoding="utf-8"))
    if fingerprint(ROOT / "models/saved/frozen.joblib") != forecast["fingerprints"]["model"]:
        _, _, strength, _ = prepare(ROOT)
        for m in forecast["group_matches"]:
            assert strength.result(m["home"], m["away"], m["country"]) == pytest.approx(m["chances"], abs=0.01)
    card = json.loads((ROOT / "reports/report_card_2026.json").read_text(encoding="utf-8"))
    assert card["forecast_sha256"] == fingerprint(ROOT / "forecasts" / NAME)


@ready
def test_shap_values_add_up_to_the_forecast():
    import joblib
    from app.core import contributions
    from models.dataset import inputs, load, swap
    model = joblib.load(ROOT / "models/saved/frozen.joblib")["models"]["Logistic regression"]
    df = load(ROOT / "data/features.csv").tail(200).reset_index(drop=True)
    steps = model.model
    odds = lambda d: (lambda s: s[:, 0] - s[:, 2])(steps.decision_function(inputs(d)))
    base = steps.steps[-1][1].intercept_
    neutral = (df["host"] == 0).to_numpy()
    want = np.where(neutral, (odds(df) - odds(swap(df))) / 2, odds(df) - (base[0] - base[2]))
    assert np.allclose(contributions(model, df).sum(axis=1), want)


@ready
def test_draws_follow_the_rules():
    from app import core
    table = pd.DataFrame(core.ratings())
    hosts = ("Morocco", "Portugal", "Spain")
    teams = core.entrants(table, hosts)
    assert len(set(teams)) == 48 and set(hosts) <= set(teams)
    conf = table.set_index("team")["confederation"]
    for seed in range(10):
        groups = core.draw(table, teams, hosts, seed)
        assert sorted(t for g in groups.values() for t in g) == sorted(teams)
        for g in groups.values():
            counts = conf[g].value_counts()
            assert counts.drop("UEFA", errors="ignore").max() <= 1 and counts.get("UEFA", 0) <= 2


@ready
@pytest.mark.parametrize("page", ["home", "match", "simulator", "team", "report", "lab", "data"])
def test_every_page_opens(page):
    from streamlit.testing.v1 import AppTest
    os.chdir(ROOT)
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=120).run()
    if page != "home":
        app.switch_page(f"views/{page}.py").run()
    assert not app.exception and not [e.value for e in app.error if "could not be shown" in e.value]


@ready
def test_real_results_rebuild_the_real_bracket():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=120).run()
    app.switch_page("views/simulator.py").run()
    next(b for b in app.button if b.label == "Use all real results").click().run()
    locks = app.session_state["locks"]["2026"]
    assert len(locks["groups"]) == 72 and len(locks["knockout"]) == 31 and locks["knockout"][104] == "Spain"


@ready
def test_typed_scores_survive_a_change_of_group():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=120).run()
    app.switch_page("views/simulator.py").run()
    locks = lambda: app.session_state["locks"]["2026"]["groups"]
    editor = lambda: f"edit-{app.session_state['opened']}"
    app.session_state["locks"]["2026"]["groups"][("Mexico", "South Africa")] = (4, 1)
    app.session_state["version"] += 1
    app.run()
    first = editor()
    for letter in ("B", "A"):
        next(g for g in app.get("button_group") if g.label == "Group").set_value(letter).run()
        assert locks() == {("Mexico", "South Africa"): (4, 1)}
    assert editor() != first


@ready
def test_typed_scores_survive_leaving_the_page():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=120).run()
    app.switch_page("views/simulator.py").run()
    app.session_state["locks"]["2026"]["groups"][("Mexico", "South Africa")] = (4, 1)
    app.session_state["version"] += 1
    app.run()
    app.switch_page("views/lab.py").run()
    app.switch_page("views/simulator.py").run()
    assert app.session_state["locks"]["2026"]["groups"] == {("Mexico", "South Africa"): (4, 1)}


@ready
def test_prepared_results_are_used_only_for_the_files_they_were_made_from(tmp_path, monkeypatch):
    import joblib
    monkeypatch.setattr(core, "READY", tmp_path)
    joblib.dump({"for": core.fingerprint(), "value": "saved"}, tmp_path / "x.joblib")
    assert core.prepared("x", lambda: "new") == "saved"
    joblib.dump({"for": "other files", "value": "saved"}, tmp_path / "x.joblib")
    assert core.prepared("x", lambda: "new") == "new"


@ready
def test_prepared_forecasts_match_fresh_ones(tmp_path):
    import joblib
    for make in (core.make_live, core.make_frozen):
        joblib.dump(make(), tmp_path / "x.joblib")
    _, strength = joblib.load(tmp_path / "x.joblib")
    for m in core.frozen()["group_matches"]:
        assert strength.result(m["home"], m["away"], m["country"]) == pytest.approx(m["chances"], abs=1e-4)


@ready
def test_a_public_copy_has_no_refresh_button(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(core, "PUBLIC", True)
    app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=120).run()
    app.switch_page("views/data.py").run()
    assert not app.exception and not [b for b in app.button if "Fetch" in b.label]
