"""Visualization functions for SDM analysis."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.stats.outliers_influence import variance_inflation_factor

from sdm.config import (
    DEFAULT_HEXBIN_GRIDSIZE,
    DEFAULT_VIF_THRESHOLD,
    LAT_CANON,
    LON_CANON,
    TARGET_COL_CANON,
)
from sdm.data import coerce_float


# === Basic Plotting Functions ===


def simple_hexbin(
    x: np.ndarray, y: np.ndarray, title: str, gridsize: int = DEFAULT_HEXBIN_GRIDSIZE
) -> None:
    """Create a hexbin plot for spatial data.

    Args:
        x: X coordinates (longitude).
        y: Y coordinates (latitude).
        title: Plot title.
        gridsize: Number of hexagons in x direction.
    """
    fig = plt.figure(figsize=(7, 5.5))
    plt.hexbin(x, y, gridsize=gridsize, mincnt=1, bins="log")
    ax = plt.gca()
    ax.set_aspect("equal")
    plt.title(title)
    plt.tight_layout()
    plt.show()


def plot_year_histogram(df: pd.DataFrame, year_col: str = "year") -> None:
    """Plot histogram of year distribution.

    Args:
        df: DataFrame with year column.
        year_col: Name of year column.
    """
    yrs = df[year_col].dropna().astype(int)
    plt.figure(figsize=(6, 4))
    plt.hist(yrs, bins=50)
    plt.xlabel("Year")
    plt.ylabel("Records")
    plt.title("Year distribution (cleaned)")
    plt.tight_layout()
    plt.show()


def plot_uncertainty_histogram(
    df: pd.DataFrame, col: str = "coordinateUncertaintyInMeters"
) -> None:
    """Plot histogram of coordinate uncertainty.

    Args:
        df: DataFrame with uncertainty column.
        col: Name of uncertainty column.
    """
    if col not in df.columns:
        print("No coordinateUncertaintyInMeters column; skipping plot.")
        return
    vals = coerce_float(df[col].dropna())
    plt.figure(figsize=(6, 4))
    plt.hist(vals, bins=60)
    plt.xlabel("Coordinate uncertainty (m)")
    plt.ylabel("Records")
    plt.title("Coordinate uncertainty distribution (cleaned)")
    plt.tight_layout()
    plt.show()


def plot_presence_hexbin(
    df: pd.DataFrame,
    lat_col: str = LAT_CANON,
    lon_col: str = LON_CANON,
    tgt: str = TARGET_COL_CANON,
) -> None:
    """Plot hexbin density maps for presence and background points.

    Args:
        df: DataFrame with coordinates and target column.
        lat_col: Name of latitude column.
        lon_col: Name of longitude column.
        tgt: Name of target column.
    """
    has_cols = all(c in df.columns for c in [lat_col, lon_col, tgt])
    if not has_cols:
        print("Missing lat/lon/target; skipping hexbin.")
        return
    # present
    d1 = df[df[tgt] == 1]
    if len(d1):
        simple_hexbin(
            d1[lon_col].to_numpy(),
            d1[lat_col].to_numpy(),
            "Occurrences (present=1) density",
        )
    # background
    d0 = df[df[tgt] == 0]
    if len(d0):
        simple_hexbin(
            d0[lon_col].to_numpy(),
            d0[lat_col].to_numpy(),
            "Background (present=0) density",
        )


# === Correlation and Multicollinearity Analysis ===


def plot_correlation_heatmap(
    dataframe: pd.DataFrame, h_size: int = 10, show_labels: bool = False
) -> None:
    """Plot Spearman correlation heatmap.

    Args:
        dataframe: DataFrame with numeric columns to correlate.
        h_size: Figure size (width).
        show_labels: Whether to show correlation values on heatmap.
    """
    # Calculate Spearman correlation coefficients
    correlation_matrix = dataframe.corr(method="spearman")

    # Create a heatmap
    plt.figure(figsize=(h_size, h_size - 2))
    plt.imshow(correlation_matrix, cmap="coolwarm", interpolation="nearest")

    # Optionally display values on the heatmap
    if show_labels:
        for i in range(correlation_matrix.shape[0]):
            for j in range(correlation_matrix.shape[1]):
                plt.text(
                    j,
                    i,
                    f"{correlation_matrix.iloc[i, j]:.2f}",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=8,
                )

    columns = dataframe.columns.tolist()
    plt.xticks(range(len(columns)), columns, rotation=90)
    plt.yticks(range(len(columns)), columns)
    plt.title("Variables Correlation Matrix")
    plt.colorbar(label="Spearman Correlation")
    plt.savefig("correlation_heatmap_plot.png")
    plt.show()


def filter_variables_by_vif(
    dataframe: pd.DataFrame, threshold: float = DEFAULT_VIF_THRESHOLD
) -> tuple[pd.DataFrame, list[str]]:
    """Filter variables by Variance Inflation Factor.

    Iteratively removes features with high VIF until all remaining
    features have VIF below threshold.

    Args:
        dataframe: DataFrame with numeric features.
        threshold: Maximum acceptable VIF value.

    Returns:
        Tuple of (filtered DataFrame, list of remaining column names).
    """
    original_columns = dataframe.columns.tolist()
    remaining_columns = original_columns[:]

    while True:
        vif_data = dataframe[remaining_columns]
        vif_values = [
            variance_inflation_factor(vif_data.values, i)
            for i in range(vif_data.shape[1])
        ]

        max_vif_index = vif_values.index(max(vif_values))
        max_vif = max(vif_values)

        if max_vif < threshold:
            break

        print(f"Removing '{remaining_columns[max_vif_index]}' with VIF {max_vif:.2f}")

        del remaining_columns[max_vif_index]

    filtered_data = dataframe[remaining_columns]
    bands = filtered_data.columns.tolist()
    print("Bands:", bands)

    return filtered_data, bands
