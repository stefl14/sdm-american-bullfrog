"""Core prediction logic for the Bullfrog SDM API."""

import logging
import sys
from typing import Optional, Dict, Any, Tuple

import joblib
import numpy as np
import pandas as pd
import rasterio
from rasterio.errors import RasterioError
import geopandas as gpd
from shapely.geometry import Point

from .config import (
    MODEL_PATH,
    TIF_DATA_PATH,
    BOUNDARY_SHAPEFILE,
    ERROR_OUTSIDE_BOUNDARY,
    ERROR_MODEL_NOT_LOADED,
    ERROR_DATA_NOT_AVAILABLE,
    ERROR_NO_DATA_VALUE,
)
from .transformers import ColumnGate, DynamicPreprocessor

# Inject custom transformers into __main__ module for pickle compatibility
# This is needed because the model was saved from a notebook where these were in __main__
sys.modules["__main__"].ColumnGate = ColumnGate
sys.modules["__main__"].DynamicPreprocessor = DynamicPreprocessor

logger = logging.getLogger(__name__)


class BullfrogPredictor:
    """Handles ML predictions for American Bullfrog habitat suitability."""

    def __init__(self):
        """Initialize the predictor with model and data."""
        self.model = None
        self.tif_dataset = None
        self.boundary = None
        self.band_names = None
        self._load_resources()

    def _load_resources(self) -> None:
        """Load ML model, boundary shapefile, and raster data.

        Raises:
            Exception: If any resource fails to load.
        """
        try:
            # Load the ML model
            logger.info(f"Loading model from {MODEL_PATH}")
            self.model = joblib.load(MODEL_PATH)
            logger.info("Model loaded successfully")

            # Load the boundary shapefile
            logger.info(f"Loading boundary from {BOUNDARY_SHAPEFILE}")
            self.boundary = gpd.read_file(BOUNDARY_SHAPEFILE)
            # Ensure CRS is WGS84 for lat/lon coordinates
            if self.boundary.crs and self.boundary.crs != "EPSG:4326":
                self.boundary = self.boundary.to_crs("EPSG:4326")
            logger.info("Boundary loaded successfully")

            # Open the raster dataset (keep open for performance)
            logger.info(f"Opening raster data from {TIF_DATA_PATH}")
            self.tif_dataset = rasterio.open(TIF_DATA_PATH)

            # Get band names from metadata
            self.band_names = list(self.tif_dataset.descriptions)
            if not any(self.band_names):  # if all are None or empty
                self.band_names = [
                    f"band_{i}" for i in range(1, self.tif_dataset.count + 1)
                ]

            logger.info(
                f"Raster data opened successfully with {self.tif_dataset.count} bands"
            )

        except Exception as e:
            logger.error(f"Failed to load resources: {e}")
            raise

    def validate_coordinates(self, latitude: float, longitude: float) -> bool:
        """Validate that coordinates are within the US boundary.

        Args:
            latitude: Latitude in decimal degrees.
            longitude: Longitude in decimal degrees.

        Returns:
            True if coordinates are within boundary, False otherwise.
        """
        try:
            # Create a point from the coordinates
            point = Point(longitude, latitude)

            # Check if point is within any of the boundary polygons
            is_within = self.boundary.geometry.contains(point).any()

            if not is_within:
                logger.warning(
                    f"Coordinates ({latitude}, {longitude}) are outside boundary"
                )

            return is_within

        except Exception as e:
            logger.error(f"Error validating coordinates: {e}")
            return False

    def extract_features(self, latitude: float, longitude: float) -> Dict[str, float]:
        """Extract environmental features from raster at given coordinates.

        Args:
            latitude: Latitude in decimal degrees.
            longitude: Longitude in decimal degrees.

        Returns:
            Dictionary of feature names to values.

        Raises:
            ValueError: If no data available at coordinates.
        """
        try:
            # Convert lat/lon to row/col in the raster
            row, col = self.tif_dataset.index(longitude, latitude)

            # Check if indices are within bounds
            if (
                row < 0
                or row >= self.tif_dataset.height
                or col < 0
                or col >= self.tif_dataset.width
            ):
                raise ValueError(ERROR_DATA_NOT_AVAILABLE)

            # Read the single pixel values from all bands
            values = self.tif_dataset.read(window=((row, row + 1), (col, col + 1)))[
                :, 0, 0
            ]

            # Check for NoData values
            nodata = self.tif_dataset.nodata
            if nodata is not None and np.any(values == nodata):
                raise ValueError(ERROR_NO_DATA_VALUE)

            # Check for NaN values
            if np.any(np.isnan(values)):
                raise ValueError(ERROR_NO_DATA_VALUE)

            # Build feature dictionary
            feat_dict = dict(zip(self.band_names, values))

            # Handle naming differences between TIF and model
            # The model expects 'distance_to_water_m' but TIF provides 'dist_to_water_m'
            if (
                "dist_to_water_m" in feat_dict
                and "distance_to_water_m" not in feat_dict
            ):
                feat_dict["distance_to_water_m"] = feat_dict["dist_to_water_m"]
                del feat_dict["dist_to_water_m"]

            logger.debug(
                f"Extracted {len(feat_dict)} features for ({latitude}, {longitude})"
            )
            return feat_dict

        except (RasterioError, IndexError) as e:
            logger.error(f"Error extracting features: {e}")
            raise ValueError(ERROR_DATA_NOT_AVAILABLE) from e

    def predict(self, latitude: float, longitude: float) -> Tuple[int, float]:
        """Make a habitat suitability prediction for given coordinates.

        Args:
            latitude: Latitude in decimal degrees.
            longitude: Longitude in decimal degrees.

        Returns:
            Tuple of (prediction, probability) where prediction is 0 or 1.

        Raises:
            ValueError: If coordinates are invalid or model not loaded.
        """
        if self.model is None:
            raise ValueError(ERROR_MODEL_NOT_LOADED)

        # Validate coordinates
        if not self.validate_coordinates(latitude, longitude):
            raise ValueError(ERROR_OUTSIDE_BOUNDARY)

        # Extract features
        features = self.extract_features(latitude, longitude)

        # Create DataFrame for prediction
        X = pd.DataFrame([features])

        # Make prediction
        try:
            y_pred = self.model.predict(X)[0]
            y_proba = self.model.predict_proba(X)[0, 1]  # Probability of class 1

            logger.info(
                f"Prediction for ({latitude}, {longitude}): {y_pred} (prob: {y_proba:.3f})"
            )

            return int(y_pred), float(y_proba)

        except Exception as e:
            logger.error(f"Error during prediction: {e}")
            raise

    def get_confidence_level(self, probability: float) -> str:
        """Convert probability to confidence level.

        Args:
            probability: Prediction probability.

        Returns:
            Confidence level string.
        """
        if probability >= 0.8:
            return "high"
        elif probability >= 0.5:
            return "medium"
        else:
            return "low"

    def close(self) -> None:
        """Clean up resources."""
        if self.tif_dataset:
            self.tif_dataset.close()
            logger.info("Closed raster dataset")

    def health_check(self) -> Dict[str, bool]:
        """Check if all resources are loaded and ready.

        Returns:
            Dictionary with health status of each component.
        """
        return {
            "model_loaded": self.model is not None,
            "data_loaded": self.tif_dataset is not None and not self.tif_dataset.closed,
            "boundary_loaded": self.boundary is not None and not self.boundary.empty,
        }
