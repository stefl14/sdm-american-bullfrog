"""Modeling pipeline and feature selection for SDM."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from sdm.config import EXCLUDE_FEATURES, TARGET_COL_CANON


# === Feature Selection Functions ===


def ks_feature_screen(
    df: pd.DataFrame,
    target: str = TARGET_COL_CANON,
    exclude: Iterable[str] = EXCLUDE_FEATURES,
    min_n: int = 20,
) -> pd.DataFrame:
    """Screen features using Kolmogorov-Smirnov test between presence/absence groups.

    Computes KS statistic for each numeric feature to measure separation
    between present (1) and absent (0) observations.

    Args:
        df: DataFrame containing features and target variable.
        target: Name of the binary target column (0/1).
        exclude: Features to exclude from screening.
        min_n: Minimum samples required in each group for testing.

    Returns:
        DataFrame with columns ['feature', 'KS_stat', 'pval'] sorted by KS_stat descending.

    Example:
        >>> ks_df = ks_feature_screen(df_processed, target='present')
        >>> top_features = ks_df[ks_df['KS_stat'] > 0.1]['feature'].tolist()
    """
    num_cols = [
        c for c in df.select_dtypes(include=[np.number]).columns if c not in exclude
    ]
    rows = []
    for c in num_cols:
        present_values = df.loc[df[target] == 1, c].dropna()
        absent_values = df.loc[df[target] == 0, c].dropna()
        if len(present_values) >= min_n and len(absent_values) >= min_n:
            ks = stats.ks_2samp(
                present_values, absent_values, alternative="two-sided", mode="asymp"
            )
            rows.append((c, float(ks.statistic), float(ks.pvalue)))
    rank_df = pd.DataFrame(rows, columns=["feature", "KS_stat", "pval"]).sort_values(
        "KS_stat", ascending=False
    )
    return rank_df


def drop_low_ks_features(
    df: pd.DataFrame, ks_df: pd.DataFrame, threshold: float
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Drop features with KS_stat < threshold.

    Args:
        df: DataFrame with features to filter.
        ks_df: DataFrame with KS statistics from ks_feature_screen.
        threshold: Minimum KS_stat to keep feature.

    Returns:
        Tuple of (df_dropped, dropped_features_df).
    """
    low = ks_df[ks_df["KS_stat"] < threshold]["feature"].tolist()
    df_dropped = df.drop(columns=[c for c in low if c in df.columns], errors="ignore")
    dropped = ks_df[ks_df["feature"].isin(low)].copy()
    return df_dropped, dropped


# === Scikit-learn Transformers ===


class ColumnGate(BaseEstimator, TransformerMixin):
    """Keep only a fixed set of columns (intersection with X).

    Clone-safe: does not mutate init params.
    """

    def __init__(self, allow: Sequence[str] | None = None):
        self.allow = allow  # keep verbatim for clone safety

    def fit(self, X: pd.DataFrame, y=None):
        if self.allow is None:
            self.columns_ = X.columns.tolist()
        else:
            self.columns_ = [c for c in X.columns if c in set(self.allow)]
        if not self.columns_:
            raise ValueError("ColumnGate: empty column set after intersection.")
        return self

    def transform(self, X: pd.DataFrame):
        return X[self.columns_]

    def get_feature_names_out(self, input_features=None):
        return np.array(self.columns_, dtype=object)


class KSSelector(BaseEstimator, TransformerMixin):
    """Keep numerical features with top-k KS or threshold against binary y (0/1)."""

    def __init__(
        self,
        min_n: int = 20,
        top_k: int | None = None,
        ks_threshold: float | None = None,
    ):
        self.min_n = min_n
        self.top_k = top_k
        self.ks_threshold = ks_threshold

    def fit(self, X: pd.DataFrame, y: np.ndarray | pd.Series):
        y = pd.Series(y, index=X.index)
        num = [c for c in X.select_dtypes(include="number").columns]
        rows = []
        for c in num:
            present_values = X.loc[y == 1, c].dropna()
            absent_values = X.loc[y == 0, c].dropna()
            if len(present_values) >= self.min_n and len(absent_values) >= self.min_n:
                ks = stats.ks_2samp(
                    present_values, absent_values, alternative="two-sided", mode="asymp"
                )
                rows.append((c, float(ks.statistic)))
        if not rows:
            self.selected_ = num  # fallback
        else:
            df = pd.DataFrame(rows, columns=["feature", "ks"]).sort_values(
                "ks", ascending=False
            )
            if self.top_k is not None:
                self.selected_ = df.head(self.top_k)["feature"].tolist()
            elif self.ks_threshold is not None:
                self.selected_ = df.loc[
                    df["ks"] >= self.ks_threshold, "feature"
                ].tolist()
            else:
                self.selected_ = df["feature"].tolist()
        return self

    def transform(self, X: pd.DataFrame):
        keep = [c for c in self.selected_ if c in X.columns]
        if not keep:
            raise ValueError(
                "KSSelector removed all features; relax thresholds or review inputs."
            )
        return X[keep]

    def get_feature_names_out(self, input_features=None):
        return np.array(self.selected_, dtype=object)


class VIFSelector(BaseEstimator, TransformerMixin):
    """Iteratively drop features with high VIF until all ≤ max_vif."""

    def __init__(self, max_vif: float = 8.0):
        self.max_vif = float(max_vif)

    def _vif_series(self, X: pd.DataFrame) -> pd.Series:
        cols = X.columns.tolist()
        v = {}
        for c in cols:
            y = X[c].values
            X_ = X.drop(columns=c).values
            if X_.shape[1] == 0:
                v[c] = 1.0
                continue
            lr = LinearRegression().fit(X_, y)
            r2 = max(0.0, min(0.999999, lr.score(X_, y)))
            v[c] = 1.0 / (1.0 - r2)
        return pd.Series(v).sort_values(ascending=False)

    def fit(self, X: pd.DataFrame, y=None):
        if X.shape[1] <= 2:
            self.selected_ = X.columns.tolist()
            return self
        Xw = X.copy()
        while True:
            s = self._vif_series(Xw)
            if (s.iloc[0] <= self.max_vif) or (len(s) <= 2):
                break
            Xw = Xw.drop(columns=s.index[0])
        self.selected_ = Xw.columns.tolist()
        return self

    def transform(self, X: pd.DataFrame):
        keep = [c for c in self.selected_ if c in X.columns]
        if not keep:
            raise ValueError(
                "VIFSelector removed all features; relax max_vif or review inputs."
            )
        return X[keep]

    def get_feature_names_out(self, input_features=None):
        return np.array(self.selected_, dtype=object)


class DynamicPreprocessor(BaseEstimator, TransformerMixin):
    """Build a ColumnTransformer at fit-time based on columns present.

    - zero_fill_cols: impute 0
    - others: median impute
    Optionally apply StandardScaler (with_mean=False).
    """

    def __init__(
        self, zero_fill_cols: Sequence[str] | None = None, scale: bool = False
    ):
        self.zero_fill_cols = zero_fill_cols  # keep as passed (clone safety)
        self.scale = bool(scale)

    def fit(self, X: pd.DataFrame, y=None):
        zset = set(self.zero_fill_cols or [])
        present = [c for c in X.columns]
        zero_keep = [c for c in present if c in zset]
        reg_keep = [c for c in present if c not in zset]
        num_steps = [("impute", SimpleImputer(strategy="median"))]
        num0_steps = [("impute0", SimpleImputer(strategy="constant", fill_value=0.0))]
        if self.scale:
            num_steps.append(("scale", StandardScaler(with_mean=False)))
            num0_steps.append(("scale", StandardScaler(with_mean=False)))
        transformers = []
        if reg_keep:
            transformers.append(("num", Pipeline(num_steps), reg_keep))
        if zero_keep:
            transformers.append(("num0", Pipeline(num0_steps), zero_keep))
        if not transformers:
            raise ValueError("DynamicPreprocessor: no columns to preprocess.")
        self.ct_ = ColumnTransformer(
            transformers=transformers, remainder="drop", verbose_feature_names_out=False
        )
        self.ct_.fit(X, y)
        return self

    def transform(self, X: pd.DataFrame):
        return self.ct_.transform(X)

    def get_feature_names_out(self, input_features=None):
        return self.ct_.get_feature_names_out()


# === Pipeline Construction ===


def make_numeric_only_pipeline(
    allowed_cols: list[str],
    X_sample: pd.DataFrame,
    zero_fill_cols: list[str] | None = None,
    scale: bool = False,
    rf_kwargs: dict[str, Any] | None = None,
) -> Pipeline:
    """Create modeling pipeline for numeric features.

    Train ONLY on `allowed_cols` (assumed numeric).
    - Regular numeric: median impute [+ optional StandardScaler]
    - Zero-fill numeric: constant=0 impute [+ optional StandardScaler]
    All other columns are dropped. Uses a dynamic preprocessor so order/selection changes are safe.

    Args:
        allowed_cols: List of column names to include.
        X_sample: Sample DataFrame to check column types.
        zero_fill_cols: Columns to fill with 0 instead of median.
        scale: Whether to apply StandardScaler.
        rf_kwargs: Additional kwargs for RandomForestClassifier.

    Returns:
        Scikit-learn Pipeline ready for fitting.
    """
    zero_fill_cols = list(zero_fill_cols or [])
    allowed_cols = [c for c in allowed_cols if c in X_sample.columns]
    # sanity: ensure all allowed are numeric in the sample frame
    non_num = [
        c for c in allowed_cols if not pd.api.types.is_numeric_dtype(X_sample[c])
    ]
    if non_num:
        raise TypeError(f"These allowed columns are not numeric in X_sample: {non_num}")

    rf_defaults = dict(n_estimators=300, max_depth=None, n_jobs=-1, random_state=42)
    if rf_kwargs:
        rf_defaults.update(rf_kwargs)

    clf = RandomForestClassifier(**rf_defaults)
    return Pipeline(
        [
            ("gate", ColumnGate(allow=allowed_cols)),
            ("pre", DynamicPreprocessor(zero_fill_cols=zero_fill_cols, scale=scale)),
            ("clf", clf),
        ]
    )
