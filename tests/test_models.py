"""Scores with known answers, and rules every model must obey."""
import numpy as np
import pandas as pd
import pytest

from features.build import COLUMNS
from models import zoo
from models.dataset import host_first, inputs, recency, swap
from models.metrics import brier, calibration_error, difference, log_losses, rps, scores
from models.train import TEST, TUNE, choose, forecast


@pytest.fixture(scope="module")
def table():
    """Random numbers in the shape of the feature table, only to exercise the code."""
    rng, n = np.random.default_rng(0), 1200
    df = pd.DataFrame({c: rng.normal(size=n) for c in COLUMNS})
    df["home_elo"], df["away_elo"] = rng.normal(1500, 150, (2, n))
    df["elo_diff"] = df["home_elo"] - df["away_elo"]
    df["date"] = pd.date_range("2010-01-01", periods=n, freq="4D").strftime("%Y-%m-%d")
    df["host"], df["host_known"] = rng.integers(-1, 2, n), 1
    df["home_score_90"] = rng.poisson(np.exp(0.3 + df["elo_diff"] / 500)).astype(float)
    df["away_score_90"] = rng.poisson(np.exp(0.3 - df["elo_diff"] / 500)).astype(float)
    df["result_90"] = np.select([df.home_score_90 > df.away_score_90, df.home_score_90 < df.away_score_90], ["H", "A"], "D")
    df[["home_played", "away_played", "home_rest_days", "away_rest_days"]] = 20
    df["competition_class"], df["home"], df["away"] = "friendly", "Brazil", "Chile"
    return df


def test_scores_on_known_forecasts():
    y = np.array([0, 2])
    sure, flat = np.eye(3)[y], np.full((2, 3), 1 / 3)
    assert brier(y, sure) == rps(y, sure) == 0 and scores(y, sure)["accuracy"] == 1
    assert log_losses(y, flat).mean() == pytest.approx(np.log(3)) and brier(y, flat) == pytest.approx(2 / 3)
    assert rps(y, flat) == pytest.approx(5 / 18)
    near, far = np.array([[0.2, 0.8, 0]]), np.array([[0.2, 0, 0.8]])
    assert rps(np.array([0]), near) < rps(np.array([0]), far)
    assert calibration_error(np.array([0, 0, 1, 1]), np.tile([0.5, 0.5, 0], (4, 1))) == 0


def test_difference_of_a_model_with_itself_is_zero():
    p = np.full((4, 3), 1 / 3)
    assert difference(np.array([0, 1, 2, 0]), p, p, ["a", "a", "b", "c"], draws=50) == (0, 0, 0)


def test_swapping_twice_changes_nothing_and_host_comes_first(table):
    pd.testing.assert_frame_equal(swap(swap(table)), table)
    assert set(host_first(table)["host"]) == {0, 1}
    assert (inputs(swap(table))["edge"] == -inputs(table)["edge"]).all()


@pytest.mark.parametrize("model", [zoo.Frequencies(), zoo.EloOnly(), zoo.Logistic(C=0.1), zoo.Goals(half_life=8),
                                   zoo.Boosting(max_iter=20), zoo.Forest(min_samples_leaf=50)], ids=lambda m: type(m).__name__)
def test_probabilities_are_valid_and_do_not_depend_on_team_order(table, model):
    model.fit(host_first(table))
    p = model.predict(table)
    assert p.shape == (len(table), 3) and np.allclose(p.sum(1), 1) and (p >= 0).all()
    assert np.allclose(p, model.predict(swap(table))[:, ::-1])


def test_dixon_coles_scorelines():
    grid = zoo.dixon_coles(np.array([1.4]), np.array([1.1]), -0.05)[0]
    plain = zoo.dixon_coles(np.array([1.4]), np.array([1.1]), 0.0)[0]
    assert grid.sum() == pytest.approx(1) and grid[0, 0] > plain[0, 0] and grid[1, 0] < plain[1, 0]


def test_walk_forward_trains_only_on_the_past(table):
    seen = []

    class Spy(zoo.Frequencies):
        def fit(self, df):
            seen.append(df["date"].max())
            return super().fit(df)
    periods = [("2015-01-01", "2015-12-31"), ("2016-01-01", "2016-12-31")]
    forecast(table, Spy, {}, periods)
    assert all(last < first for last, (first, _) in zip(seen, periods))


def test_the_world_cup_is_outside_every_period():
    assert max(end for _, end in TUNE) < min(start for start, _ in TEST) and max(end for _, end in TEST) == "2026-06-10"


def test_choice_rule_and_recency(table):
    s = lambda loss, cal: {"log_loss": loss, "calibration_error": cal}
    assert choose({"a": s(0.8600, 0.03), "b": s(0.8605, 0.01), "c": s(0.88, 0.0)}) == "b"
    weights = recency(table, 8)
    assert weights[-1] == 1 and (np.diff(weights) >= 0).all() and recency(table, None).min() == 1
