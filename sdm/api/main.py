"""FastAPI application for American Bullfrog SDM predictions."""

import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import (
    API_TITLE,
    API_VERSION,
    API_DESCRIPTION,
    LOG_LEVEL,
    LOG_FORMAT,
    HEALTH_CHECK_OK,
)
from .models import (
    PredictionRequest,
    PredictionResponse,
    ErrorResponse,
    HealthResponse,
    LocationInfo,
)
from .predictor import BullfrogPredictor

# Configure logging
logging.basicConfig(level=LOG_LEVEL, format=LOG_FORMAT)
logger = logging.getLogger(__name__)

# Global predictor instance
predictor: Optional[BullfrogPredictor] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle - startup and shutdown.

    Args:
        app: FastAPI application instance.
    """
    # Startup
    global predictor
    logger.info("Starting up API service...")
    try:
        predictor = BullfrogPredictor()
        logger.info("API service started successfully")
    except Exception as e:
        logger.error(f"Failed to start service: {e}")
        raise

    yield

    # Shutdown
    logger.info("Shutting down API service...")
    if predictor:
        predictor.close()
    logger.info("API service shut down successfully")


# Create FastAPI app
app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description=API_DESCRIPTION,
    lifespan=lifespan,
)

# Add CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_model=Dict[str, str])
async def root() -> Dict[str, str]:
    """Root endpoint with API information.

    Returns:
        Dictionary with API information.
    """
    return {
        "name": API_TITLE,
        "version": API_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint.

    Returns:
        Health status of the service.

    Raises:
        HTTPException: If service is unhealthy.
    """
    if not predictor:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service is not initialized",
        )

    health_status = predictor.health_check()

    is_healthy = all(health_status.values())

    if not is_healthy:
        return HealthResponse(
            status="unhealthy",
            model_loaded=health_status.get("model_loaded", False),
            data_loaded=health_status.get("data_loaded", False),
            message="Service is not fully operational",
        )

    return HealthResponse(
        status="healthy",
        model_loaded=health_status.get("model_loaded", False),
        data_loaded=health_status.get("data_loaded", False),
        message=HEALTH_CHECK_OK,
    )


@app.post(
    "/predict",
    response_model=PredictionResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid coordinates"},
        422: {"model": ErrorResponse, "description": "Validation error"},
        503: {"model": ErrorResponse, "description": "Service unavailable"},
    },
)
async def predict(request: PredictionRequest) -> PredictionResponse:
    """Predict habitat suitability for American Bullfrog at given coordinates.

    Args:
        request: Prediction request with latitude and longitude.

    Returns:
        Prediction response with binary prediction and probability.

    Raises:
        HTTPException: If prediction fails or coordinates are invalid.
    """
    if not predictor:
        logger.error("Predictor not initialized")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction service is not available",
        )

    try:
        # Make prediction
        prediction, probability = predictor.predict(
            latitude=request.latitude,
            longitude=request.longitude,
        )

        # Get confidence level
        confidence = predictor.get_confidence_level(probability)

        # Build response
        response = PredictionResponse(
            prediction=prediction,
            probability=round(probability, 4),
            location=LocationInfo(
                latitude=request.latitude,
                longitude=request.longitude,
            ),
            confidence=confidence,
        )

        logger.info(
            f"Successful prediction for ({request.latitude}, {request.longitude}): "
            f"pred={prediction}, prob={probability:.4f}"
        )

        return response

    except ValueError as e:
        # Handle validation errors (outside boundary, no data, etc.)
        error_msg = str(e)
        logger.warning(f"Validation error: {error_msg}")

        # Determine appropriate error code
        if "outside" in error_msg.lower() or "boundary" in error_msg.lower():
            error_code = "OUTSIDE_BOUNDARY"
        elif "nodata" in error_msg.lower() or "no data" in error_msg.lower():
            error_code = "NO_DATA"
        else:
            error_code = "INVALID_LOCATION"

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": error_msg,
                "details": {
                    "latitude": request.latitude,
                    "longitude": request.longitude,
                },
                "code": error_code,
            },
        )

    except Exception as e:
        # Handle unexpected errors
        logger.error(f"Prediction failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "Prediction failed due to internal error",
                "details": {"message": str(e)},
                "code": "INTERNAL_ERROR",
            },
        )


@app.exception_handler(404)
async def not_found_handler(request, exc):
    """Handle 404 errors.

    Args:
        request: Request that caused the error.
        exc: Exception instance.

    Returns:
        JSON response with error details.
    """
    return JSONResponse(
        status_code=404,
        content={
            "error": "Endpoint not found",
            "details": {"path": str(request.url.path)},
            "code": "NOT_FOUND",
        },
    )


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    """Handle 500 errors.

    Args:
        request: Request that caused the error.
        exc: Exception instance.

    Returns:
        JSON response with error details.
    """
    logger.error(f"Internal server error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "details": {"message": "An unexpected error occurred"},
            "code": "INTERNAL_ERROR",
        },
    )
