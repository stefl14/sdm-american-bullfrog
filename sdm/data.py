"""Data loading, filtering, quality control, and spatial operations for SDM."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

try:
    import geopandas as gpd
except ImportError:
    gpd = None

from sdm.config import (
    COORD_UNCERTAINTY_MAX_M,
    DEFAULT_GRID_SIZE_KM,
    DEDUP_SUBSET,
    KEEP_BASIS_OF_RECORD,
    LAT_CANON,
    LON_CANON,
    METERS_PER_DEGREE_APPROX,
    METERS_PER_DEGREE_LATITUDE,
    TARGET_COL_CANON,
)

# Column name standardization mapping
CANON = {
    "decimalLatitude": "lat",
    "decimalLongitude": "lon",
    "Latitude": "lat",
    "Longitude": "lon",
}


# === Data Loading Functions ===


def coerce_float(s: pd.Series) -> pd.Series:
    """Convert series to numeric, coercing errors to NaN."""
    return pd.to_numeric(s, errors="coerce")


def to_int_safe(s: pd.Series) -> pd.Series:
    """Convert series to nullable integer type."""
    return pd.to_numeric(s, errors="coerce").astype("Int64")


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize key columns: lat/lon, year, present -> TARGET_COL_CANON.

    Args:
        df: DataFrame with potentially non-standard column names.

    Returns:
        DataFrame with standardized column names.
    """
    d = df.copy()
    # lat/lon
    if "decimalLatitude" in d.columns and "decimalLongitude" in d.columns:
        d.rename(
            columns={"decimalLatitude": "lat", "decimalLongitude": "lon"}, inplace=True
        )
    elif "latitude" in d.columns and "longitude" in d.columns:
        d.rename(columns={"latitude": "lat", "longitude": "lon"}, inplace=True)

    # year
    if "year" not in d.columns:
        # Try derive from eventDate
        if "eventDate" in d.columns:
            y = pd.to_datetime(d["eventDate"], errors="coerce").dt.year
            d["year"] = y
    d["year"] = to_int_safe(d.get("year", pd.Series(index=d.index)))

    # presence / present
    if TARGET_COL_CANON not in d.columns:
        if "presence" in d.columns:
            d.rename(columns={"presence": TARGET_COL_CANON}, inplace=True)
        elif "present" in d.columns:
            # already present
            pass
        else:
            # Try species vs background convention
            if "species" in d.columns:
                # Heuristic: any non-null species indicates presence
                d[TARGET_COL_CANON] = d["species"].notna().astype(int)
            else:
                # Fallback to zeros; user should set this explicitly if needed
                d[TARGET_COL_CANON] = 0
    return d


def load_data(
    fg_path: Path,
    bg_path: Path,
    single_sep: str = "\t",
    fg_sep: str = "\t",
    bg_sep: str = "\t",
) -> pd.DataFrame:
    """Load data from foreground/background files.

    Args:
        fg_path: Path to foreground (presence) data.
        bg_path: Path to background data.
        single_sep: Separator for single file (unused).
        fg_sep: Separator for foreground file.
        bg_sep: Separator for background file.

    Returns:
        Combined DataFrame with standardized columns.
    """
    dfs = []
    print(f"Reading foreground: {fg_path}")
    df_fg = pd.read_csv(fg_path, sep=fg_sep, low_memory=False)
    # Heuristic present=1 for foreground
    df_fg["present"] = 1
    dfs.append(df_fg)
    print(f"Reading background: {bg_path}")
    df_bg = pd.read_csv(bg_path, sep=bg_sep, low_memory=False)
    # Heuristic present=0 for background
    df_bg["present"] = 0
    dfs.append(df_bg)
    df = pd.concat(dfs, ignore_index=True)
    df = standardize_columns(df)
    # ensure lat/lon numeric
    for c in ["lat", "lon"]:
        if c in df.columns:
            df[c] = coerce_float(df[c])
    return df


def save_table(df: pd.DataFrame, path: Path) -> None:
    """Save DataFrame to CSV with directory creation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


# === Quality Control Functions ===


def ok_issue_cell(val) -> bool:
    """Return True for acceptable 'issue' values."""
    if pd.isna(val):
        return True
    # Reject geospatial issues or zero coordinates markers
    bad_tokens = [
        "ZERO_COORDINATE",
        "COUNTRY_COORDINATE_MISMATCH",
        "COORDINATE_OUT_OF_RANGE",
    ]
    txt = str(val).upper()
    return not any(tok in txt for tok in bad_tokens)


def _filter_basis_of_record(df: pd.DataFrame) -> pd.Series:
    """Create mask for valid basis of record."""
    return df["basisOfRecord"].astype(str).str.upper().isin(KEEP_BASIS_OF_RECORD)


def _filter_coordinate_uncertainty(df: pd.DataFrame) -> pd.Series:
    """Create mask for coordinate uncertainty threshold."""
    if (
        COORD_UNCERTAINTY_MAX_M is None
        or "coordinateUncertaintyInMeters" not in df.columns
    ):
        return pd.Series(True, index=df.index)
    coord_uncertainty = coerce_float(df["coordinateUncertaintyInMeters"]).round()
    return coord_uncertainty.isna() | (coord_uncertainty <= COORD_UNCERTAINTY_MAX_M)


def _filter_coordinate_validity(df: pd.DataFrame) -> pd.Series:
    """Create mask for valid lat/lon coordinates."""
    if LAT_CANON in df.columns and LON_CANON in df.columns:
        return valid_latlon(df, LAT_CANON, LON_CANON)
    return pd.Series(True, index=df.index)


def valid_latlon(
    df: pd.DataFrame, lat_col: str = LAT_CANON, lon_col: str = LON_CANON
) -> pd.Series:
    """Check if lat/lon values are within valid ranges.

    Args:
        df: DataFrame with coordinate columns.
        lat_col: Name of latitude column.
        lon_col: Name of longitude column.

    Returns:
        Boolean series indicating valid coordinates.
    """
    lat_ok = df[lat_col].between(-90, 90)
    lon_ok = df[lon_col].between(-180, 180)
    return lat_ok & lon_ok


def filter_records(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Apply quality control filters and deduplication to GBIF records.

    Filters records based on basis of record, coordinate uncertainty,
    and lat/lon validity. Then removes duplicates based on configured columns.

    Args:
        df: DataFrame containing GBIF occurrence records.

    Returns:
        Tuple containing:
            - Filtered and deduplicated DataFrame
            - Dictionary with statistics (start, filtered, deduped counts)

    Example:
        >>> df_clean, stats = filter_records(df_raw)
        >>> print(f"Retained {stats['deduped']} of {stats['start']} records")
    """
    stats = {}

    df_filtered = df.copy()
    initial_count = len(df_filtered)
    stats["start"] = initial_count

    # Apply filters using helper functions
    mask_basis = _filter_basis_of_record(df_filtered)
    mask_issue = (
        df_filtered["issue"].map(ok_issue_cell)
        if "issue" in df_filtered.columns
        else pd.Series(True, index=df_filtered.index)
    )
    mask_unc = _filter_coordinate_uncertainty(df_filtered)
    mask_ll = _filter_coordinate_validity(df_filtered)

    mask_all = mask_basis & mask_issue & mask_unc & mask_ll
    df_filtered = df_filtered.loc[mask_all].copy()
    stats["filtered"] = len(df_filtered)

    # Deduplicate
    subset = [c for c in DEDUP_SUBSET if c in df_filtered.columns]
    if subset:
        df_filtered = df_filtered.drop_duplicates(subset=subset)
    stats["deduped"] = len(df_filtered)

    # Ensure canonical target col is int 0/1
    df_filtered[TARGET_COL_CANON] = (
        coerce_float(df_filtered[TARGET_COL_CANON]).fillna(0).astype(int)
    )

    return df_filtered, stats


def summarize_counts(title: str, df: pd.DataFrame) -> None:
    """Print summary statistics for a DataFrame.

    Args:
        title: Title for the summary.
        df: DataFrame to summarize.
    """
    print(f"\n=== {title} ===")
    print(f"Rows: {len(df):,} | Columns: {len(df.columns)}")
    if TARGET_COL_CANON in df.columns:
        vc = df[TARGET_COL_CANON].value_counts(dropna=False).sort_index()
        print("Target counts:")
        print(vc.to_string())


# === Spatial Operations ===


def grid_block_ids(
    df: pd.DataFrame,
    cell_km: float = DEFAULT_GRID_SIZE_KM,
    lat_col: str = LAT_CANON,
    lon_col: str = LON_CANON,
) -> pd.Series:
    """Simple lat/lon grid block IDs (approx by degrees).

    Args:
        df: DataFrame with coordinate columns.
        cell_km: Grid cell size in kilometers.
        lat_col: Name of latitude column.
        lon_col: Name of longitude column.

    Returns:
        Series of grid cell IDs as strings.
    """
    deg = cell_km / (METERS_PER_DEGREE_LATITUDE / 1000)
    gx = np.floor(df[lon_col] / deg).astype(int)
    gy = np.floor(df[lat_col] / deg).astype(int)
    return gx.astype(str) + ":" + gy.astype(str)


def kmeans_block_ids(
    df: pd.DataFrame,
    k: int = 10,
    lat_col: str = LAT_CANON,
    lon_col: str = LON_CANON,
    random_state: int = 42,
) -> pd.Series:
    """Create spatial blocks using K-means clustering.

    Args:
        df: DataFrame with coordinate columns.
        k: Number of clusters.
        lat_col: Name of latitude column.
        lon_col: Name of longitude column.
        random_state: Random seed for reproducibility.

    Returns:
        Series of cluster IDs as strings.
    """
    X = df[[lon_col, lat_col]].to_numpy()
    lab = KMeans(n_clusters=k, random_state=random_state, n_init=10).fit_predict(X)
    return pd.Series(lab, index=df.index).astype(str)


def spatial_thin_greedy(gdf: gpd.GeoDataFrame, min_dist_m: float) -> gpd.GeoDataFrame:
    """Greedy spatial thinning: keep a point if it's >= min_dist_m from already kept points.

    Args:
        gdf: GeoDataFrame with point geometries.
        min_dist_m: Minimum distance in meters between points.

    Returns:
        Spatially thinned GeoDataFrame.
    """
    if gpd is None:
        raise ImportError("GeoPandas is required for spatial_thin_greedy")

    kept_idx = []
    # Build an rtree if available for speed; fallback to naive
    try:
        from shapely.strtree import STRtree

        geoms = gdf.geometry.values
        tree = STRtree(geoms)
        for i, geom in enumerate(geoms):
            # Skip if any kept within min_dist_m
            nearby = tree.query(geom.buffer(min_dist_m))
            # If no intersection with kept set, accept
            if not any(
                idx in kept_idx
                for idx in [gdf.index[j] for j, g in enumerate(geoms) if g in nearby]
            ):
                kept_idx.append(gdf.index[i])
    except Exception:
        # Naive O(n^2)
        for idx, geom in gdf.geometry.items():
            too_close = False
            for kid in kept_idx:
                if gdf.geometry.loc[kid].distance(geom) < min_dist_m:
                    too_close = True
                    break
            if not too_close:
                kept_idx.append(idx)
    return gdf.loc[kept_idx]


def spatial_thin_grid_fast(
    df: pd.DataFrame, min_distance_m: float, lat_col: str, lon_col: str
) -> pd.DataFrame:
    """Fast O(n) grid-based spatial thinning.

    Reduces spatial clustering by keeping only one point per grid cell,
    where grid size is determined by the minimum distance requirement.

    Args:
        df: DataFrame with coordinate columns.
        min_distance_m: Minimum distance between points in meters.
        lat_col: Latitude column name.
        lon_col: Longitude column name.

    Returns:
        Spatially thinned DataFrame with one point per grid cell.

    Example:
        >>> df_thinned = spatial_thin_grid_fast(df, 1000, 'lat', 'lon')
        >>> print(f"Reduced from {len(df)} to {len(df_thinned)} points")
    """
    if len(df) == 0:
        return df.copy()

    # Convert distance to approximate degrees
    # At equator: 1 degree ≈ 111,320m
    # Use more conservative approximation to ensure we don't under-thin
    grid_size_deg = min_distance_m / METERS_PER_DEGREE_APPROX

    # Create grid cell assignments
    df_work = df.copy()
    df_work["_grid_lat"] = (df_work[lat_col] / grid_size_deg).round().astype(int)
    df_work["_grid_lon"] = (df_work[lon_col] / grid_size_deg).round().astype(int)
    df_work["_grid_cell"] = (
        df_work["_grid_lat"].astype(str) + "_" + df_work["_grid_lon"].astype(str)
    )

    # Keep first occurrence in each grid cell
    # (you could add ranking here by uncertainty, date, etc.)
    df_thinned = df_work.drop_duplicates(subset=["_grid_cell"], keep="first")

    # Remove temporary columns
    df_thinned = df_thinned.drop(columns=["_grid_lat", "_grid_lon", "_grid_cell"])

    return df_thinned
