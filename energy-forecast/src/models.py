"""The demand models. Same inputs for all, from `features.build`. One forecast in MW for each half-hour.

Every setting is either fixed below or chosen inside the training days, never on the days that are scored.
"""
import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

sklearn.set_config(assume_finite=True, skip_parameter_validation=True)  # faster: empty values are refused before

GROUPS = {
    "calendar": ["weekday", "off", "off_minus_7d", "off_minus_2d", "off_minus_1d", "off_plus_1d", "season_sin", "season_cos"],
    "recent history": [f"{target}_{name}" for target in ("demand", "solar")
                       for name in ("2d_ago", "7d_ago", "14d_ago", "week_mean")]
                      + ["demand_this_morning", "demand_same_morning_last_week"],
    "weather": ["temperature_2m", "relative_humidity_2m", "cloud_cover", "shortwave_radiation", "heating", "cooling"],
}
PENALTIES = [0.1, 1, 10, 100, 1000]
INNER_DAYS = 56  # the last eight weeks of the training days choose the penalty
TREES = dict(n_estimators=200, learning_rate=0.1, num_leaves=31, max_bin=63, min_child_samples=40, subsample=0.8, subsample_freq=1,
             colsample_bytree=0.8, random_state=0, n_jobs=1, deterministic=True, force_col_wise=True, verbose=-1)


class Linear:
    """One regularised linear regression for each of the 48 half-hours."""

    def _table(self, x: pd.DataFrame) -> np.ndarray:
        table = x.drop(columns="slot")
        if "weekday" in table:  # a number from 0 to 6 means nothing to a linear model
            for number in range(1, 7):
                table[f"weekday_{number}"] = (table["weekday"] == number).astype(float)
            table = table.drop(columns="weekday")
        return table.to_numpy(float)

    def _fit(self, x, y, penalty):
        table, demand, slots = self._table(x), y.to_numpy(float), x["slot"].to_numpy()
        fitted = {}
        for slot in range(48):
            rows = slots == slot
            scaler = StandardScaler().fit(table[rows])
            fitted[slot] = scaler, Ridge(alpha=penalty).fit(scaler.transform(table[rows]), demand[rows])
        return fitted

    def _predict(self, fitted, x):
        table, slots, result = self._table(x), x["slot"].to_numpy(), np.full(len(x), np.nan)
        for slot, (scaler, model) in fitted.items():
            rows = slots == slot
            result[rows] = model.predict(scaler.transform(table[rows]))
        return pd.Series(result, x.index)

    def fit(self, x: pd.DataFrame, y: pd.Series):
        limit = x.index.max().normalize() - pd.Timedelta(days=INNER_DAYS - 1)
        # Two days before the first inner day, as in real life: the day in between is not finished at 9:00.
        early, late = x.index < limit - pd.Timedelta(days=1), x.index >= limit
        errors = {p: (self._predict(self._fit(x[early], y[early], p), x[late]) - y[late]).abs().mean() for p in PENALTIES}
        self.penalty = min(errors, key=errors.get)
        self.fitted = self._fit(x, y, self.penalty)
        return self

    def predict(self, x: pd.DataFrame) -> pd.Series:
        return self._predict(self.fitted, x)


class Trees:
    """LightGBM on the demand itself. It cannot go above or below what it has seen."""

    def fit(self, x: pd.DataFrame, y: pd.Series):
        self.model = lgb.LGBMRegressor(**TREES).fit(x, y)
        return self

    def predict(self, x: pd.DataFrame) -> pd.Series:
        return pd.Series(self.model.predict(x), x.index)


class LinearThenTrees:
    """The linear model first, then LightGBM learns what is left. The linear part can follow new temperatures."""

    def fit(self, x: pd.DataFrame, y: pd.Series):
        self.linear = Linear().fit(x, y)
        self.trees = Trees().fit(x, y - self.linear.predict(x))
        return self

    def predict(self, x: pd.DataFrame) -> pd.Series:
        return self.linear.predict(x) + self.trees.predict(x)


MODELS = {"linear": Linear, "lightgbm": Trees, "linear_then_lightgbm": LinearThenTrees}
