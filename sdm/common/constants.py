"""Constants for NatureMetrics project."""

# ==============================================================================
# Geospatial Constants
# ==============================================================================

# Coordinate system constants
KM_PER_DEGREE_LATITUDE = 111.0  # Approximate km per degree latitude
MAX_COORDINATE_UNCERTAINTY_METERS = 1000
COORDINATE_PRECISION_DEGREES = 0.01  # Minimum coordinate precision in degrees
DEFAULT_GRID_SIZE_KM = 1.0

# Coordinate bounds (for validation)
MIN_LATITUDE = -90.0
MAX_LATITUDE = 90.0
MIN_LONGITUDE = -180.0
MAX_LONGITUDE = 180.0

# Spatial analysis defaults
DEFAULT_SPATIAL_BLOCK_SIZE_DEGREES = 5.0
SPATIAL_BLOCK_ID_MULTIPLIER = 1000  # For creating unique block IDs

# ==============================================================================
# Earth Engine Constants
# ==============================================================================

# Default Earth Engine extraction parameters
DEFAULT_EE_SCALE_METERS = 1000  # 1km resolution
EE_MAX_PIXELS = 1e8  # Maximum pixels for Earth Engine operations
EE_COLLECTION_TIMEOUT_SECONDS = 300

# Earth Engine dataset identifiers
EE_SRTM_ELEVATION = "USGS/SRTMGL1_003"
EE_WORLDCLIM_TEMP = "WORLDCLIM/V1/TEMP"
EE_WORLDCLIM_PREC = "WORLDCLIM/V1/PREC"

# ==============================================================================
# WorldClim Constants
# ==============================================================================

# WorldClim data URLs and configuration
WORLDCLIM_BASE_URL = "https://biogeo.ucdavis.edu/data/worldclim/v2.1/"
WORLDCLIM_RESOLUTIONS = ["10m", "5m", "2.5m", "30s"]  # Arc-minutes/seconds
DEFAULT_WORLDCLIM_RESOLUTION = "30s"

# ==============================================================================
# Machine Learning Constants
# ==============================================================================

# Random seeds for reproducibility
DEFAULT_RANDOM_SEED = 42
SPATIAL_CV_RANDOM_SEED = 42
MOCK_DATA_RANDOM_SEED = 42

# MaxEnt modeling defaults
DEFAULT_MAX_ITERATIONS = 1000
DEFAULT_CONVERGENCE_THRESHOLD = 1e-5
DEFAULT_REGULARIZATION_MULTIPLIER = 1.0

# Cross-validation defaults
DEFAULT_CV_FOLDS = 5
MIN_SAMPLES_PER_FOLD = 10

# ==============================================================================
# Data Processing Constants
# ==============================================================================

# File processing limits
MAX_RECORDS_PER_CHUNK = 10000
DEFAULT_BATCH_SIZE = 1000

# Temporal defaults
DEFAULT_START_YEAR = 2000
DEFAULT_END_YEAR = 2024

# Mock data generation ranges
MOCK_TEMPERATURE_RANGE = (-50, 50)  # Celsius
MOCK_PRECIPITATION_RANGE = (0, 5000)  # mm
MOCK_ELEVATION_RANGE = (0, 8000)  # meters
MOCK_GENERIC_RANGE = (0, 1000)  # Generic environmental variable

# ==============================================================================
# Quality Control Constants
# ==============================================================================

# Data validation thresholds
MIN_OCCURRENCE_RECORDS = 50
MAX_NULL_PERCENTAGE = 20.0  # Maximum percentage of null values allowed
MIN_COORDINATE_PRECISION_DECIMAL_PLACES = 3

# Spatial outlier detection
OUTLIER_DETECTION_QUANTILE = 0.95
MAX_DISTANCE_FROM_CENTROID_KM = 2000

# ==============================================================================
# Background Data Constants
# ==============================================================================

# Background point generation
DEFAULT_BACKGROUND_RATIO = 5.0  # Background points per occurrence point
MAX_BACKGROUND_POINTS = 50000
MIN_BACKGROUND_POINTS = 1000

# Background quality thresholds
BACKGROUND_RATIO_EXCELLENT = 10.0
BACKGROUND_RATIO_VERY_GOOD = 5.0
BACKGROUND_RATIO_GOOD = 3.0
BACKGROUND_RATIO_FAIR = 2.0
BACKGROUND_RATIO_ADEQUATE = 1.0

# SDM Analysis Constants
EXPECTED_AMPHIBIAN_RECORDS_GLOBAL = 49656  # Based on historical data
SDM_RETENTION_RATE = 0.7  # 70% retention after quality filters
CELLS_TO_RECORDS_RATIO = 0.2  # 20% of records become unique cells
OVERLAP_ESTIMATE_RATIO = 0.15  # 15% overlap between species

# ==============================================================================
# File and Directory Constants
# ==============================================================================

# Standard file extensions
RASTER_EXTENSIONS = [".tif", ".tiff", ".asc", ".bil", ".nc"]
DATA_EXTENSIONS = [".csv", ".txt", ".tsv"]
ARCHIVE_EXTENSIONS = [".zip", ".tar.gz", ".tar", ".gz"]

# Default directory names
DEFAULT_DATA_DIR = "data"
DEFAULT_OUTPUT_DIR = "output"
DEFAULT_RESULTS_DIR = "results"
DEFAULT_CACHE_DIR = ".cache"

# ==============================================================================
# GBIF API Constants
# ==============================================================================

# GBIF API Configuration
GBIF_API_BASE_URL = "https://api.gbif.org/v1"
GBIF_DOWNLOAD_ENDPOINT = f"{GBIF_API_BASE_URL}/occurrence/download"
GBIF_WEB_BASE_URL = "https://www.gbif.org"
GBIF_REGISTRATION_URL = f"{GBIF_WEB_BASE_URL}/user/profile"

# Taxon Keys (from GBIF Backbone Taxonomy)
AMERICAN_BULLFROG_TAXON_KEY = 2427091  # Lithobates catesbeianus
EXAMPLE_FROG_TAXON_KEY = 2427088  # Rana clamitans (for examples)

# Amphibian Order Keys
AMPHIBIAN_ORDER_ANURA = 952  # Frogs and toads
AMPHIBIAN_ORDER_CAUDATA = 953  # Salamanders and newts
AMPHIBIAN_ORDER_GYMNOPHIONA = 775  # Caecilians

# Default GBIF data identifiers
DEFAULT_BULLFROG_DOWNLOAD_KEY = "0050469-250827131500795"

# ==============================================================================
# API and Network Constants
# ==============================================================================

# HTTP request settings
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30
MAX_RETRY_ATTEMPTS = 3
RETRY_BACKOFF_FACTOR = 2

# Download chunk size
DEFAULT_DOWNLOAD_CHUNK_SIZE = 8192  # bytes

# GBIF-specific timeout values
DEFAULT_DOWNLOAD_TIMEOUT = 1800  # 30 minutes in seconds
BACKGROUND_DOWNLOAD_TIMEOUT = 3600  # 1 hour in seconds

# File size conversions
BYTES_TO_KB = 1024
BYTES_TO_MB = 1024 * 1024

# ==============================================================================
# Logging Constants
# ==============================================================================

# Log levels and formats
DEFAULT_LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Progress reporting intervals
PROGRESS_REPORT_INTERVAL = 1000  # Report progress every N records

# ==============================================================================
# MaxEnt Constants
# ==============================================================================

# MaxEnt Configuration
DEFAULT_JAVA_PATH = "/opt/homebrew/opt/openjdk@11/bin/java"
MAXENT_JAR_NAME = "maxent.jar"
DEFAULT_MAXENT_ITERATIONS = 500
DEFAULT_MAXENT_MEMORY = "2048m"
DEFAULT_MAXENT_TIMEOUT = 300  # 5 minutes per fold

# Species
AMERICAN_BULLFROG_SPECIES = "Lithobates_catesbeianus"

# MaxEnt Parameters
DEFAULT_MAXENT_THREADS = 2
DEFAULT_BETA_MULTIPLIER = 1.0
DEFAULT_TEST_PERCENTAGE = 25
