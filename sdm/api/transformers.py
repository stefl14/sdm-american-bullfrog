"""Custom transformers for ML pipeline compatibility."""

from typing import Optional, Sequence

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class ColumnGate(BaseEstimator, TransformerMixin):
    """Keep only a fixed set of columns (intersection with X).

    Clone-safe: does not mutate init params.
    """

    def __init__(self, allow: Optional[Sequence[str]] = None):
        """Initialize ColumnGate transformer.

        Args:
            allow: Sequence of column names to keep. If None, keeps all columns.
        """
        self.allow = allow  # keep verbatim for clone safety

    def fit(self, X: pd.DataFrame, y=None):
        """Fit the transformer and determine columns to keep.

        Args:
            X: Input DataFrame.
            y: Target values (unused).

        Returns:
            Self for method chaining.

        Raises:
            ValueError: If no columns remain after intersection.
        """
        if self.allow is None:
            self.columns_ = X.columns.tolist()
        else:
            self.columns_ = [c for c in X.columns if c in set(self.allow)]

        if not self.columns_:
            raise ValueError("ColumnGate: empty column set after intersection.")

        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Transform X by selecting only the allowed columns.

        Args:
            X: Input DataFrame.

        Returns:
            DataFrame with only the selected columns.
        """
        return X[self.columns_]

    def get_feature_names_out(self, input_features=None) -> np.ndarray:
        """Get output feature names.

        Args:
            input_features: Ignored.

        Returns:
            Array of column names.
        """
        return np.array(self.columns_, dtype=object)


class DynamicPreprocessor(BaseEstimator, TransformerMixin):
    """Build a ColumnTransformer at fit-time based on the columns currently present.

    - zero_fill_cols: impute 0
    - others: median impute
    Optionally apply StandardScaler (with_mean=False).
    """

    def __init__(
        self, zero_fill_cols: Optional[Sequence[str]] = None, scale: bool = False
    ):
        """Initialize DynamicPreprocessor.

        Args:
            zero_fill_cols: Columns to fill with zeros instead of median.
            scale: Whether to apply StandardScaler.
        """
        self.zero_fill_cols = zero_fill_cols  # keep as passed (clone safety)
        self.scale = bool(scale)

    def fit(self, X: pd.DataFrame, y=None):
        """Fit the preprocessor by building the appropriate ColumnTransformer.

        Args:
            X: Input DataFrame.
            y: Target values (unused).

        Returns:
            Self for method chaining.

        Raises:
            ValueError: If no columns to preprocess.
        """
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
        """Transform X using the fitted ColumnTransformer.

        Args:
            X: Input DataFrame.

        Returns:
            Transformed array.
        """
        return self.ct_.transform(X)
