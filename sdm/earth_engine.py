"""Earth Engine and raster operations for SDM."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.io import DatasetReader
from shapely.geometry import Point as SPoint, box, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from sdm.config import (
    DEFAULT_MAX_TRIES_MULTIPLIER,
    PathsEE,
    TriSourceConfig,
)


# === Data Structures ===


@dataclass
class TileSet:
    """Container for multiple raster datasets."""

    datasets: list[DatasetReader]

    def close(self):
        """Close all datasets."""
        for ds in self.datasets:
            try:
                ds.close()
            except Exception:
                pass


# === Raster I/O Functions ===


def open_tiles(dl_dir: Path, prefix: str) -> TileSet:
    """Open all GeoTIFF tiles matching prefix.

    Args:
        dl_dir: Directory containing tiles.
        prefix: Filename prefix to match.

    Returns:
        TileSet containing opened datasets.

    Raises:
        FileNotFoundError: If no matching tiles found.
    """
    paths = sorted(Path(dl_dir).glob(f"{prefix}*.tif"))
    if not paths:
        raise FileNotFoundError(f"No tiles found in {dl_dir} with prefix {prefix}")
    dsets = [rasterio.open(str(p)) for p in paths]
    return TileSet(dsets)


def read_band_names(tif_path: str) -> list[str]:
    """Read band names from GeoTIFF metadata.

    Args:
        tif_path: Path to GeoTIFF file.

    Returns:
        List of band names.
    """
    with rasterio.open(tif_path) as ds:
        return [ds.descriptions[i] or f"band_{i + 1}" for i in range(ds.count)]


def raster_to_feature_vector(tif_path: str, lat: float, lon: float) -> pd.DataFrame:
    """Extract feature vector from raster at given coordinates.

    Args:
        tif_path: Path to GeoTIFF file.
        lat: Latitude coordinate.
        lon: Longitude coordinate.

    Returns:
        One-row DataFrame with named features from bands.
    """
    with rasterio.open(tif_path) as ds:
        # Get band names from metadata (fall back to generic names if missing)
        band_names = ds.descriptions
        if not any(band_names):  # if all are None or empty
            band_names = [f"band_{i}" for i in range(1, ds.count + 1)]

        # Convert lon/lat -> row/col
        row, col = ds.index(lon, lat)

        # Read the single pixel values from all bands
        values = ds.read(window=((row, row + 1), (col, col + 1)))[:, 0, 0]

    # Build dict and DataFrame row
    feat_dict = dict(zip(band_names, values))
    X = pd.DataFrame([feat_dict])
    return X


# === Spatial Domain Operations ===


def domain_from_region_and_tiles(region_geojson: dict, tiles: TileSet) -> BaseGeometry:
    """Compute intersection of region polygon and raster coverage.

    Args:
        region_geojson: GeoJSON dict representing region.
        tiles: TileSet with raster datasets.

    Returns:
        Shapely geometry of valid domain.

    Raises:
        ValueError: If region doesn't intersect raster coverage.
    """
    region_poly = shape(region_geojson)
    raster_boxes = [
        box(ds.bounds.left, ds.bounds.bottom, ds.bounds.right, ds.bounds.top)
        for ds in tiles.datasets
    ]
    raster_union = unary_union(raster_boxes)
    domain = region_poly.intersection(raster_union)
    if domain.is_empty:
        raise ValueError(
            "Region polygon does not intersect raster coverage. Check CRS/extents."
        )
    return domain


def random_points_in_polygon(
    domain: BaseGeometry, n: int, rng: random.Random
) -> list[tuple[float, float]]:
    """Generate random points within polygon.

    Args:
        domain: Polygon to sample within.
        n: Number of points to generate.
        rng: Random number generator.

    Returns:
        List of (lon, lat) tuples.
    """
    minx, miny, maxx, maxy = domain.bounds
    pts, tries, max_tries = [], 0, max(10_000, n * DEFAULT_MAX_TRIES_MULTIPLIER)
    while len(pts) < n and tries < max_tries:
        x, y = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        if domain.contains(SPoint(x, y)):
            pts.append((x, y))
        tries += 1
    return pts


def sample_points(
    datasets: Sequence[DatasetReader],
    lonlat: Sequence[tuple[float, float]],
    n_bands: int,
) -> np.ndarray:
    """Sample raster values at given coordinates.

    For each (lon, lat), sample the first dataset whose bounds contain it.
    Returns array shape (N, n_bands), NaNs where no dataset covers the point.
    Assumes rasters and coords are in the same CRS (EPSG:4326 if exporting from EE).

    Args:
        datasets: Sequence of raster datasets.
        lonlat: Sequence of (lon, lat) coordinates.
        n_bands: Number of bands expected.

    Returns:
        Array of sampled values, shape (N, n_bands).
    """
    out: list[np.ndarray] = []
    for x, y in lonlat:
        got = None
        for ds in datasets:
            b = ds.bounds
            if (b.left <= x <= b.right) and (b.bottom <= y <= b.top):
                # ds.sample returns shape (1, n_bands); we take [0]
                got = list(ds.sample([(x, y)]))[0]
                break
        if got is None:
            got = np.full((n_bands,), np.nan, dtype="float32")
        out.append(got)
    if not out:
        return np.empty((0, n_bands), dtype="float32")
    return np.vstack(out)


# === Assembly Functions ===


def _coords_from_df(df: pd.DataFrame, present_val: int) -> list[tuple[float, float]]:
    """Extract coordinates for records with specific present value."""
    sub = df.loc[df["present"] == present_val, ["lon", "lat"]].astype(float)
    return list(map(tuple, sub.itertuples(index=False, name=None)))


def _df_from_samples(
    values: np.ndarray,
    coords: Sequence[tuple[float, float]],
    band_names: Sequence[str],
    present: int,
    obs_source: str,
) -> pd.DataFrame:
    """Create DataFrame from sampled values and metadata."""
    out = pd.DataFrame(values, columns=band_names)
    if len(coords):
        lons, lats = zip(*coords, strict=False)
    else:
        lons, lats = [], []
    out["lon"] = lons
    out["lat"] = lats
    out["present"] = present
    out["obs_source"] = obs_source
    return out


def _bg_count(n_positive: int, ratio: float, max_points: int) -> int:
    """Calculate number of background points to generate."""
    return int(min(max_points, max(0, n_positive) * ratio))


def assemble_tri_source(
    df_all_real: pd.DataFrame,  # contains ALL real rows: target (1) + other amphibians (0)
    region_geojson: dict,
    paths: PathsEE,
    cfg: TriSourceConfig,
) -> pd.DataFrame:
    """Assemble dataset from target, background, and synthetic points.

    - Samples rasters for ALL real points (both present=1 and present=0 from other amphibians).
    - Adds uniformly sampled synthetic background over region∩raster_coverage.
    - Preserves `present`, adds `obs_source` and `sample_weight`.

    Args:
        df_all_real: DataFrame with real occurrence points.
        region_geojson: GeoJSON dict of study region.
        paths: PathsEE configuration.
        cfg: TriSourceConfig with sampling parameters.

    Returns:
        Combined DataFrame with environmental values and metadata.
    """
    # open rasters
    tiles: TileSet = open_tiles(paths.dl_dir, paths.export_prefix)

    try:
        # prepare domain
        domain = domain_from_region_and_tiles(region_geojson, tiles)

        # split coords
        df_all = df_all_real.copy()
        df_all["present"] = df_all["present"].astype(int)

        tgt_coords = _coords_from_df(df_all, 1)
        oth_coords = _coords_from_df(df_all, 0)

        # sample real points
        n_bands = len(cfg.band_names)
        tgt_vals = sample_points(tiles.datasets, tgt_coords, n_bands)
        oth_vals = sample_points(tiles.datasets, oth_coords, n_bands)

        tgt_df = _df_from_samples(
            tgt_vals, tgt_coords, cfg.band_names, 1, "gbif_target"
        )
        oth_df = _df_from_samples(
            oth_vals, oth_coords, cfg.band_names, 0, "gbif_other_amph"
        )

        # background points
        rng = random.Random(cfg.bg.rng_seed)
        n_bg = _bg_count(len(tgt_coords), cfg.bg.ratio_per_positive, cfg.bg.max_points)
        bg_coords = random_points_in_polygon(domain, n_bg, rng) if n_bg > 0 else []
        bg_vals = sample_points(tiles.datasets, bg_coords, n_bands)
        bg_df = _df_from_samples(bg_vals, bg_coords, cfg.band_names, 0, "synthetic_bg")

        # combine
        all_df = pd.concat([tgt_df, oth_df, bg_df], ignore_index=True)

        # weights
        all_df["sample_weight"] = (
            all_df["obs_source"].map(cfg.weights.by_source).fillna(1.0)
        )

        return all_df

    finally:
        tiles.close()


def save_tri_source_csv(df: pd.DataFrame, out_csv: Path) -> None:
    """Save tri-source DataFrame to CSV.

    Args:
        df: DataFrame to save.
        out_csv: Output CSV path.
    """
    df.to_csv(out_csv, index=False)
