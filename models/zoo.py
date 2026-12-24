"""The candidates. All share fit(df) and predict(df) -> home, draw, away probabilities."""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import poisson
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from models.dataset import host_first, inputs, recency, swap, target

GOALS = np.arange(13)


class Model:
    half_life = None

    def predict(self, df):
        """Probabilities in the order the teams are given."""
        turned = (df["host"] == -1).to_numpy()
        ready = host_first(df)
        p = self._raw(ready)
        neutral = ((ready["host"] == 0) & (ready["host_known"] == 1)).to_numpy()
        if neutral.any():
            p[neutral] = (p[neutral] + self._raw(swap(ready[neutral]))[:, ::-1]) / 2
        p[turned] = p[turned][:, ::-1]
        return p


class Frequencies(Model):
    """The share of home wins, draws and away wins so far."""
    def fit(self, df):
        self.p = np.bincount(target(df), minlength=3) / len(df)
        return self

    def _raw(self, df):
        return np.tile(self.p, (len(df), 1))


class Classifier(Model):
    columns = None

    def __init__(self, half_life=None, **settings):
        self.half_life, self.settings = half_life, settings

    def _x(self, df):
        x = inputs(df)
        return x[self.columns] if self.columns else x

    def fit(self, df):
        self.model = self._make()
        weight = {f"{self.model.steps[-1][0]}__sample_weight" if hasattr(self.model, "steps") else "sample_weight": recency(df, self.half_life)}
        self.model.fit(self._x(df), target(df), **weight)
        return self

    def _raw(self, df):
        return self.model.predict_proba(self._x(df))


class Logistic(Classifier):
    def _make(self):
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, **self.settings))


class EloOnly(Logistic):
    """Baseline: only the rating gap, with home advantage."""
    columns = ["edge"]


class Forest(Classifier):
    def _make(self):
        return RandomForestClassifier(n_estimators=300, n_jobs=2, random_state=0, **self.settings)


class Boosting(Classifier):
    def _make(self):
        return HistGradientBoostingClassifier(early_stopping=False, random_state=0, **self.settings)


def dixon_coles(lam, mu, rho):
    """Score matrices with the Dixon-Coles correction for 0-0, 1-0, 0-1 and 1-1."""
    grid = poisson.pmf(GOALS, lam[:, None])[:, :, None] * poisson.pmf(GOALS, mu[:, None])[:, None, :]
    grid[:, 0, 0] *= 1 - lam * mu * rho
    grid[:, 0, 1] *= 1 + lam * rho
    grid[:, 1, 0] *= 1 + mu * rho
    grid[:, 1, 1] *= 1 - rho
    grid = np.clip(grid, 0, None)
    return grid / grid.sum((1, 2), keepdims=True)


class Goals(Model):
    """Expected goals for each side from a Poisson regression, then every scoreline."""
    def __init__(self, half_life=None, alpha=1e-3):
        self.half_life, self.alpha = half_life, alpha

    def fit(self, df):
        df = df[df["home_score_90"].notna()]
        other, weight = swap(df), recency(df, self.half_life)
        x = np.vstack([inputs(df).to_numpy(float), inputs(other).to_numpy(float)])
        y = np.concatenate([df["home_score_90"], df["away_score_90"]]).astype(float)
        self.model = make_pipeline(StandardScaler(), PoissonRegressor(alpha=self.alpha, max_iter=1000))
        self.model.fit(x, np.minimum(y, 10), poissonregressor__sample_weight=np.tile(weight, 2))
        lam, mu = self.rates(df)
        hs, as_ = df["home_score_90"].to_numpy(int), df["away_score_90"].to_numpy(int)

        def loss(rho):
            t = np.ones(len(hs))
            t = np.where((hs == 0) & (as_ == 0), 1 - lam * mu * rho, t)
            t = np.where((hs == 0) & (as_ == 1), 1 + lam * rho, t)
            t = np.where((hs == 1) & (as_ == 0), 1 + mu * rho, t)
            t = np.where((hs == 1) & (as_ == 1), 1 - rho, t)
            return -(weight * np.log(np.clip(t, 1e-9, None))).sum()
        self.rho = float(minimize_scalar(loss, bounds=(-0.2, 0.2), method="bounded").x)
        return self

    def rates(self, df):
        """Expected goals after 90 minutes for the first and the second team."""
        return (np.clip(self.model.predict(inputs(d).to_numpy(float)), 0.05, 8) for d in (df, swap(df)))

    def score_matrix(self, df):
        return dixon_coles(*self.rates(df), self.rho)

    def _raw(self, df):
        grid = self.score_matrix(df)
        home = np.tril(np.ones(grid.shape[1:]), -1)
        return np.stack([(grid * home).sum((1, 2)), np.trace(grid, axis1=1, axis2=2), (grid * home.T).sum((1, 2))], 1)
