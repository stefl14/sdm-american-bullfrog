# American Bullfrog SDM Prediction API

FastAPI-based REST API for predicting American Bullfrog (Lithobates catesbeianus) habitat suitability based on geographic coordinates within the continental United States.

## Features

- **Habitat Suitability Prediction**: Binary classification (suitable/unsuitable) with probability scores
- **Boundary Validation**: Ensures coordinates are within continental US boundaries
- **Environmental Feature Extraction**: Extracts predictor variables from 1km resolution raster data
- **Fast Response Times**: Model and data loaded once at startup for optimal performance
- **Comprehensive Error Handling**: Clear error messages for invalid inputs
- **Interactive Documentation**: Swagger UI available at `/docs`

## Requirements

- Python 3.13+
- All dependencies in `pyproject.toml`
- Required data files:
  - `models/bullfrog_rf_numeric_only.joblib` - Trained Random Forest model
  - `data/ee_tiles/bullfrog_predictors_1km.tif` - Environmental predictor raster (1km resolution)
  - `data/boundaries/continental_usa_boundary.shp` - US boundary shapefile (with .shx, .dbf, .prj files)

## Installation

```bash
# Install dependencies
make install

# Or with uv directly
uv sync
```

## Running the API

### Option 1: Using Make (Recommended)
```bash
make api
```

### Option 2: Uvicorn directly
```bash
uv run uvicorn sdm.api.main:app --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

## API Endpoints

### 1. Health Check
```bash
GET /health
```
Returns the health status of the service, including model and data loading status.

### 2. Prediction
```bash
POST /predict
Content-Type: application/json

{
  "latitude": 41.5,
  "longitude": -99.8
}
```

#### Success Response (200 OK):
```json
{
  "prediction": 1,
  "probability": 0.8923,
  "location": {
    "latitude": 41.5,
    "longitude": -99.8
  },
  "confidence": "high"
}
```

- `prediction`: 0 (unsuitable) or 1 (suitable)
- `probability`: Probability of suitability (0.0 to 1.0)
- `confidence`: "high" (≥0.8), "medium" (≥0.5), or "low" (<0.5)

#### Error Response (400 Bad Request):
```json
{
  "error": "Coordinates are outside the continental United States boundary",
  "details": {
    "latitude": 51.5,
    "longitude": -0.1276
  },
  "code": "OUTSIDE_BOUNDARY"
}
```

### 3. API Documentation
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Testing the API

### Quick Test
```bash
# Test with a valid US coordinate
curl -X POST "http://localhost:8000/predict" \
  -H "Content-Type: application/json" \
  -d '{"latitude": 41.5, "longitude": -99.8}'
```

### Comprehensive Test Suite
```bash
# Run the test script
uv run python test_api.py

```

## Configuration

Edit `src/api/config.py` to modify:
- Server host/port settings
- File paths for model and data
- Validation boundaries
- Error messages
- Logging configuration

## Error Codes

- `OUTSIDE_BOUNDARY`: Coordinates are outside continental US
- `NO_DATA`: No environmental data available at location
- `INVALID_LOCATION`: Invalid coordinate values
- `INTERNAL_ERROR`: Server-side error

## Performance Notes

- Model and data are loaded once at startup
- Raster file handle kept open for fast pixel extraction
- Typical response time: <100ms per prediction
- Can handle multiple concurrent requests

## Development

### Adding New Features
1. Update Pydantic models in `models.py`
2. Add business logic to `predictor.py`
3. Update API endpoints in `main.py`
4. Update configuration in `config.py`

### Custom Transformers
The `ColumnGate` transformer in `transformers.py` is required for model deserialization. Do not remove or modify without updating the model pipeline.

## Troubleshooting

### Model Loading Error
Ensure `bullfrog_rf_numeric_only.joblib` exists and was created with compatible scikit-learn version.

### Raster Data Error
Verify `data/ee_tiles/bullfrog_predictors_1km.tif` exists and is not corrupted.

### Boundary Validation Error
Check all shapefile components are present (.shp, .shx, .dbf, .prj).

### Connection Refused
Ensure the API is running and accessible on the configured host/port.

## License

See main project LICENSE file.