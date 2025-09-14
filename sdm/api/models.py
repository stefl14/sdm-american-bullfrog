"""Pydantic models for API request and response validation."""

from typing import Optional, Dict, Any

from pydantic import BaseModel, Field, field_validator


class PredictionRequest(BaseModel):
    """Request model for habitat suitability prediction."""

    latitude: float = Field(
        ...,
        description="Latitude coordinate (decimal degrees)",
        ge=-90.0,
        le=90.0,
        examples=[41.5],
    )
    longitude: float = Field(
        ...,
        description="Longitude coordinate (decimal degrees)",
        ge=-180.0,
        le=180.0,
        examples=[-99.8],
    )

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, v: float) -> float:
        """Validate latitude is a reasonable value.

        Args:
            v: Latitude value.

        Returns:
            Validated latitude.

        Raises:
            ValueError: If latitude is invalid.
        """
        if not -90 <= v <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees")
        return v

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, v: float) -> float:
        """Validate longitude is a reasonable value.

        Args:
            v: Longitude value.

        Returns:
            Validated longitude.

        Raises:
            ValueError: If longitude is invalid.
        """
        if not -180 <= v <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees")
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"latitude": 41.5, "longitude": -99.8},
                {"latitude": 39.7392, "longitude": -104.9903},
            ]
        }
    }


class LocationInfo(BaseModel):
    """Location information in the response."""

    latitude: float = Field(..., description="Input latitude")
    longitude: float = Field(..., description="Input longitude")


class PredictionResponse(BaseModel):
    """Response model for habitat suitability prediction."""

    prediction: int = Field(
        ..., description="Binary prediction (0=unsuitable, 1=suitable)", ge=0, le=1
    )
    probability: float = Field(
        ...,
        description="Probability of habitat suitability",
        ge=0.0,
        le=1.0,
    )
    location: LocationInfo = Field(..., description="Input location coordinates")
    confidence: str = Field(
        ...,
        description="Confidence level based on probability",
        examples=["high", "medium", "low"],
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "prediction": 1,
                    "probability": 0.89,
                    "location": {"latitude": 41.5, "longitude": -99.8},
                    "confidence": "high",
                }
            ]
        }
    }


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details"
    )
    code: Optional[str] = Field(None, description="Error code for debugging")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "error": "Coordinates are outside the continental United States boundary",
                    "details": {"latitude": 51.5, "longitude": -0.1276},
                    "code": "OUTSIDE_BOUNDARY",
                }
            ]
        }
    }


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str = Field(..., description="Service health status")
    model_loaded: bool = Field(..., description="Whether ML model is loaded")
    data_loaded: bool = Field(
        ..., description="Whether environmental data is accessible"
    )
    message: str = Field(..., description="Health status message")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "status": "healthy",
                    "model_loaded": True,
                    "data_loaded": True,
                    "message": "Service is healthy and ready to accept predictions",
                }
            ]
        }
    }
