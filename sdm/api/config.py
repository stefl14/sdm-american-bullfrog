"""Configuration settings for the Bullfrog SDM API."""

from pathlib import Path

# Base directory (project root)
BASE_DIR = Path(__file__).parent.parent.parent

# File paths
MODEL_PATH = BASE_DIR / "models" / "bullfrog_rf_numeric_only.joblib"
TIF_DATA_PATH = BASE_DIR / "data" / "ee_tiles" / "bullfrog_predictors_1km.tif"
BOUNDARY_SHAPEFILE = BASE_DIR / "data" / "boundaries" / "continental_usa_boundary.shp"

# API Configuration
API_TITLE = "American Bullfrog SDM Prediction API"
API_VERSION = "1.0.0"
API_DESCRIPTION = """
API for predicting American Bullfrog (Lithobates catesbeianus) habitat suitability
based on environmental features extracted from geographic coordinates within the
continental United States.
"""

# Server Configuration
HOST = "0.0.0.0"
PORT = 8000
DEBUG = False
RELOAD = False

# Validation settings
MIN_LATITUDE = 24.0  # Approximate southern US border
MAX_LATITUDE = 49.5  # Approximate northern US border
MIN_LONGITUDE = -125.0  # Approximate western US border
MAX_LONGITUDE = -66.0  # Approximate eastern US border

# Error messages
ERROR_OUTSIDE_BOUNDARY = (
    "Coordinates are outside the continental United States boundary"
)
ERROR_MODEL_NOT_LOADED = "Model is not loaded. Please restart the service."
ERROR_DATA_NOT_AVAILABLE = "Environmental data not available at these coordinates"
ERROR_INVALID_COORDINATES = "Invalid coordinate values provided"
ERROR_NO_DATA_VALUE = "No environmental data available at this location (NoData pixel)"

# Response messages
HEALTH_CHECK_OK = "Service is healthy and ready to accept predictions"

# Logging configuration
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
