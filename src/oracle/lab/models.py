"""Modelos de probabilidad de subida P(CALL gana | x) con calibración temporal.

Esquema por pliegue (todo dentro del entrenamiento del pliegue, en orden temporal):
- 70 % inicial: ajuste;
- 15 % siguiente: parada temprana (LightGBM);
- 15 % final: calibración isotónica.
Los umbrales de decisión se aplican a probabilidades calibradas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import lightgbm as lgb
import numpy as np
from hmmlearn.hmm import GaussianHMM
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier, export_text

SEED = 20261206


class Predictor(Protocol):
    def predict_raw(self, x: np.ndarray) -> np.ndarray: ...


def time_split(n: int, fit: float = 0.70, es: float = 0.15) -> tuple[slice, slice, slice]:
    a, b = int(n * fit), int(n * (fit + es))
    return slice(0, a), slice(a, b), slice(b, n)


@dataclass
class Imputer:
    med: np.ndarray
    mu: np.ndarray
    sd: np.ndarray

    @classmethod
    def fit(cls, x: np.ndarray) -> Imputer:
        med = np.nanmedian(x, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        xi = np.where(np.isfinite(x), x, med)
        sd = xi.std(axis=0)
        return cls(med, xi.mean(axis=0), np.where(sd > 0, sd, 1.0))

    def transform(self, x: np.ndarray, scale: bool) -> np.ndarray:
        xi = np.where(np.isfinite(x), x, self.med)
        return (xi - self.mu) / self.sd if scale else xi


@dataclass
class Logit:
    imp: Imputer
    m: LogisticRegression

    @classmethod
    def train(cls, x: np.ndarray, y: np.ndarray) -> Logit:
        imp = Imputer.fit(x)
        m = LogisticRegression(C=0.05, max_iter=300)
        m.fit(np.clip(imp.transform(x, True), -8, 8), y)
        return cls(imp, m)

    def predict_raw(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.m.predict_proba(np.clip(self.imp.transform(x, True), -8, 8))[:, 1])


@dataclass
class Tree3:
    imp: Imputer
    m: DecisionTreeClassifier

    @classmethod
    def train(cls, x: np.ndarray, y: np.ndarray, min_leaf: int = 5000) -> Tree3:
        imp = Imputer.fit(x)
        m = DecisionTreeClassifier(max_depth=3, min_samples_leaf=min_leaf, random_state=SEED)
        m.fit(imp.transform(x, False), y)
        return cls(imp, m)

    def predict_raw(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.m.predict_proba(self.imp.transform(x, False))[:, 1])

    def rules_text(self, names: list[str]) -> str:
        return str(export_text(self.m, feature_names=names, decimals=3))


@dataclass
class Gbm:
    m: Any  # lightgbm.LGBMClassifier
    best_iter: int

    @classmethod
    def train(
        cls, x: np.ndarray, y: np.ndarray, x_es: np.ndarray, y_es: np.ndarray, n_jobs: int = 4
    ) -> Gbm:
        m = lgb.LGBMClassifier(
            n_estimators=1000,
            learning_rate=0.03,
            num_leaves=31,
            min_child_samples=3000,
            subsample=0.7,
            subsample_freq=1,
            colsample_bytree=0.7,
            reg_lambda=10.0,
            random_state=SEED,
            n_jobs=n_jobs,
            deterministic=True,
            force_col_wise=True,
            verbose=-1,
        )
        m.fit(
            x,
            y,
            eval_set=[(x_es, y_es)],
            eval_metric="binary_logloss",
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        return cls(m, int(m.best_iteration_ or m.n_estimators))

    def predict_raw(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.m.predict_proba(x, num_iteration=self.best_iter)[:, 1])

    def importance(self) -> np.ndarray:
        b = self.m.booster_
        return np.asarray(b.feature_importance(importance_type="gain"), dtype=float)


@dataclass
class Calibrated:
    base: Predictor
    iso: IsotonicRegression

    @classmethod
    def fit(cls, base: Predictor, x_cal: np.ndarray, y_cal: np.ndarray) -> Calibrated:
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        iso.fit(base.predict_raw(x_cal), y_cal)
        return cls(base, iso)

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self.iso.predict(self.base.predict_raw(x)))


# ----------------------------------------------------------------------------- HMM filtrado
@dataclass
class FilteredHMM:
    """HMM gaussiano (diagonal) ajustado una vez; probabilidades FILTRADAS (solo pasado)."""

    start: np.ndarray
    trans: np.ndarray
    means: np.ndarray
    var: np.ndarray
    order: np.ndarray  # estados ordenados por varianza de la primera variable

    @classmethod
    def fit(cls, x: np.ndarray, n_states: int = 3) -> FilteredHMM:
        m = GaussianHMM(n_components=n_states, covariance_type="diag", n_iter=60, random_state=SEED)
        m.fit(x)
        var = np.asarray(m.covars_)[:, np.arange(x.shape[1]), np.arange(x.shape[1])]
        return cls(
            np.asarray(m.startprob_),
            np.asarray(m.transmat_),
            np.asarray(m.means_),
            var,
            np.argsort(var[:, 0]),
        )

    def filter(self, x: np.ndarray) -> np.ndarray:
        """P(estado_t | x_1..x_t) para cada t (recursión hacia delante normalizada)."""
        ll = -0.5 * (
            ((x[:, None, :] - self.means[None]) ** 2) / self.var[None]
            + np.log(2 * np.pi * self.var)[None]
        ).sum(axis=2)
        b = np.exp(ll - ll.max(axis=1, keepdims=True))
        out = np.empty_like(b)
        a = self.start.copy()
        tr = self.trans
        for t in range(b.shape[0]):
            a = (a @ tr) * b[t] if t else a * b[t]
            s = a.sum()
            a = a / s if s > 0 else np.full_like(a, 1.0 / a.size)
            out[t] = a
        return np.asarray(out[:, self.order])
