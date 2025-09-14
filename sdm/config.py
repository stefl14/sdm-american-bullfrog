from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    work_dir: Path
    fg_csv: Path | None
    bg_csv: Path | None
    out_clean_csv: Path
    tif_predictors: Path | None


@dataclass(frozen=True)
class PathsEE:
    dl_dir: Path  # directory with multiband tiles
    export_prefix: str  # filename prefix of tiles
    out_csv: Path


@dataclass(frozen=True)
class CVConfig:
    n_splits: int = 5
    block_method: str = "grid"  # or "kmeans"
    grid_km: float = 50.0
    random_state: int = 42


@dataclass(frozen=True)
class FeaturesConfig:
    target_col: str = "presence"
    lat_col: str = "lat"
    lon_col: str = "lon"
    exclude: tuple[str, ...] = (
        "presence",
        "lat",
        "lon",
        "year",
        "eventDate",
        "landcover_name",
    )


@dataclass(frozen=True)
class ModelConfig:
    allowed_numeric: Sequence[str] | None = None  # late gate
    n_estimators: int = 400
    max_depth: int | None = None
    n_jobs: int = -1
    random_state: int = 42


@dataclass(frozen=True)
class BackgroundSpec:
    ratio_per_positive: float = 1.0
    max_points: int = 300_000
    rng_seed: int = 42


@dataclass(frozen=True)
class Weights:
    by_source: Mapping[str, float] = None

    def __post_init__(self):
        if self.by_source is None:
            object.__setattr__(
                self,
                "by_source",
                {
                    "gbif_target": 1.0,
                    "gbif_other_amph": 1.0,
                    "synthetic_bg": 0.3,
                },
            )


@dataclass(frozen=True)
class TriSourceConfig:
    band_names: Sequence[str]
    weights: Weights = Weights()
    bg: BackgroundSpec = BackgroundSpec()


@dataclass(frozen=True)
class LandCoverConfig:
    source_col: str = "landcover_worldcover"
    name_col: str = "landcover_name"
    prefix: str = "lc"
    keep_raw_code: bool = True
    keep_name_col: bool = True
    # ESA WorldCover legend (extend if needed)
    code_to_name: Mapping[int, str] = field(
        default_factory=lambda: {
            0: "no_data",
            10: "tree_cover",
            20: "shrubland",
            30: "grassland",
            40: "cropland",
            50: "built_up",
            60: "bare_sparse_vegetation",
            70: "snow_ice",
            80: "permanent_water",
            90: "herbaceous_wetland",
            95: "mangroves",
            100: "moss_lichen",
        }
    )
    include_unknown_bucket: bool = True  # ensure stable columns if unseen codes appear

    def all_category_names(self) -> Sequence[str]:
        names = list(self.code_to_name.values())
        if self.include_unknown_bucket and "unknown" not in names:
            names.append("unknown")
        return names


# === 2. Configuration ===

# ---- Input data ----
# If your exact filenames differ, update these here (single source or split foreground/background).

SINGLE_INPUT: Path | None = Path(
    "data/lithobates_catesbeianus_us_2000-all.csv"
)  # optional unified file
SINGLE_INPUT_SEP = "\t"  # change to "," if CSV

FG_INPUT: Path | None = Path(
    "data/lithobates_catesbeianus_us_2000-all.csv"
)  # presence / occurrences
FG_INPUT_SEP = "\t"

BG_INPUT: Path | None = Path(
    "data/amphibians_background_us_2000-all.csv"
)  # background points
BG_INPUT_SEP = "\t"

# ---- Outputs ----
OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_CLEAN_CSV = OUTPUT_DIR / "bullfrog_clean.csv"
OUTPUT_THIN_CSV = OUTPUT_DIR / "bullfrog_thinned.csv"
OUTPUT_THIN_WITH_EE_CSV = OUTPUT_DIR / "bullfrog_thinned_with_ee.csv"

# ---- CRS ----
CRS_WGS84 = "EPSG:4326"
CRS_PROJECTED = "EPSG:5070"  # NAD83 / Conus Albers (meters)

# ---- QC thresholds & switches ----
COORD_UNCERTAINTY_MAX_M: int | None = 1000  # None to ignore
YEAR_MIN, YEAR_MAX = 1900, 2025  # adjust to taste
DEDUP_SUBSET = [
    "occurrenceID",
    "institutionCode",
    "catalogNumber",
    "eventDate",
    "decimalLatitude",
    "decimalLongitude",
]
KEEP_BASIS_OF_RECORD = {
    "HUMAN_OBSERVATION",
    "MACHINE_OBSERVATION",
    "OBSERVATION",
    "PRESERVED_SPECIMEN",
}

# ---- Spatial thinning ----
DO_THIN = True
THIN_MIN_DIST_M = 1000  # 5 km grid cell (example)

# ---- Modeling config ----
TARGET_COL_CANON = "present"  # we will standardize to this
LAT_CANON, LON_CANON = "lat", "lon"  # standardized names
BLOCK_METHOD = "grid"  # "grid" or "kmeans"
N_FOLDS = 5

# ---- Earth Engine / geemap sampling (optional) ----
EE_RUN = True  # set True if you want to run EE sampling (requires auth)
N_BG_RANDOM = 5000  # number of random background points in region (if generating)

# Metadata features (not exogenous variables)
EXCLUDE_FEATURES = [
    LON_CANON,
    LAT_CANON,
    TARGET_COL_CANON,
    "obs_source",
    "sample_weight",
]
EXCLUDE_FEATURES_EDA = EXCLUDE_FEATURES + ["landcover_worldcover", "landcover_name"]

# ---- Geospatial Constants ----
METERS_PER_DEGREE_LATITUDE = 111320  # More precise value at equator
METERS_PER_DEGREE_APPROX = 110000  # Conservative approximation for thinning
DEFAULT_GRID_SIZE_KM = 50.0  # For spatial blocking
DEFAULT_VIF_THRESHOLD = 10.0  # For multicollinearity removal
DEFAULT_KS_MIN_N = 20  # Minimum samples for KS test

# ---- Modeling Constants ----
DEFAULT_N_ESTIMATORS = 300  # Random Forest trees
DEFAULT_MAX_TRIES_MULTIPLIER = 80  # For random point generation
DEFAULT_HEXBIN_GRIDSIZE = 120  # For hexbin plots
