# NatureMetrics

Species Distribution Modeling (SDM) toolkit for analyzing American Bullfrog (*Lithobates catesbeianus*) distribution using GBIF occurrence data and environmental predictors.

## Overview

This project provides a comprehensive pipeline for species distribution modeling with a focus on:
- Robust spatial cross-validation techniques
- Environmental feature extraction from Earth Engine
- Multiple modeling approaches (Random Forest, MaxEnt)
- API for real-time predictions

## Quick Start

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd naturemetrics

# Install dependencies using uv
make install

# For development
make dev-install
```

### Configuration

Set up your GBIF credentials (if downloading new data):

```bash
cp .env.example .env
# Edit .env with your GBIF credentials
```

## American Bullfrog Analysis

### Data Download

Download American Bullfrog occurrence data:

```bash
# Download BOTH presence and background amphibian data (recommended)
make download-bullfrog

# Filter the downloaded data for quality
make filter-bullfrog
```

The `download-bullfrog` command will:
1. Fetch occurrence records from GBIF for *Lithobates catesbeianus* (American Bullfrog)
2. Download background amphibian occurrences (excluding bullfrog) for SDM
3. Filter to USA records from year 2000 onwards
4. Save both datasets in the `data/` directory

The `filter-bullfrog` command applies quality filters:
- Maximum coordinate uncertainty: 1000m
- Removes duplicates and invalid coordinates
- Creates SDM-ready dataset

### Main Analysis

The primary analysis workflow is in the notebook:
- **`bullfrog_sdm_analysis.ipynb`** - Complete SDM pipeline with environmental feature extraction, model training, and evaluation

This notebook demonstrates:
- Data loading and preprocessing
- Environmental variable extraction using Google Earth Engine
- Spatial cross-validation setup
- Model training (Random Forest), TODO: MaxEnt with response curves/niche analysis
- Result visualization and interpretation

### Key Results

The analysis achieves:
- **AUC ~0.7** without tuning using **hard negatives** 
- Proper spatial cross-validation
- Robust predictions across continental USA

## Project Structure

```
naturemetrics/
├── sdm/                          # Main source modules
│   ├── gbif/                    # GBIF data download and processing
│   ├── api/                     # FastAPI prediction service
│   ├── common/                  # Shared utilities
│   ├── config.py                # Configuration constants
│   ├── data.py                  # Data loading and preprocessing
│   ├── earth_engine.py          # Google Earth Engine integration
│   ├── modeling.py              # SDM model implementations
│   └── visualization.py         # Plotting and maps
├── models/                       # Trained models
│   ├── bullfrog_rf_numeric_only.joblib  # Production RF model (used by API)
│   └── bullfrog_rf.joblib      # Alternative RF model
├── data/                        # Data files
│   ├── ee_tiles/                # Environmental raster data
│   │   └── bullfrog_predictors_1km.tif  # 1km resolution predictors
│   ├── boundaries/              # Geographic boundary files
│   │   └── continental_usa_boundary.*   # US boundary shapefile
│   └── [downloaded GBIF data]  # Species occurrence data
├── bullfrog_sdm_analysis.ipynb  # Main analysis notebook
├── Makefile                     # Development and pipeline commands
├── CLAUDE.md                   # Development guidelines
└── README.md                   # This file
```

### Key Modules

- **`sdm/gbif/`** - GBIF API integration for occurrence data download
- **`sdm/data.py`** - Data preprocessing and quality control
- **`sdm/earth_engine.py`** - Environmental feature extraction
- **`sdm/modeling.py`** - Random Forest and MaxEnt implementations
- **`sdm/api/`** - RESTful API for model predictions

## API

The project includes a FastAPI service for real-time SDM predictions.

### Required Files for API

Before running the API, ensure these files exist:
- **Model**: `models/bullfrog_rf_numeric_only.joblib` - Trained Random Forest model
- **Raster Data**: `data/ee_tiles/bullfrog_predictors_1km.tif` - Environmental predictors (1km resolution)
- **Boundary**: `data/boundaries/continental_usa_boundary.shp` (plus .shx, .dbf, .prj files)

See [API_SETUP.md](API_SETUP.md) for detailed setup instructions.

### Running the API

```bash
# Start the API server
make api

# API will be available at http://localhost:8000
# Documentation at http://localhost:8000/docs
```

### API Endpoints

- `POST /predict` - Single location prediction
- `POST /predict/batch` - Multiple location predictions
- `GET /health` - Service health check

For detailed API documentation, see the [API documentation](sdm/api/README.md).

## Development

### Code Quality

```bash
# Run all quality checks
make lint

# Format code
make format

# Type checking
make typecheck

# Run tests
make test
```

### Development Guidelines

### Available Commands

Run `make help` to see all available commands. Key commands include:

**Data Pipeline:**
- `make download-bullfrog` - Download American Bullfrog and background amphibian data

**Development:**
- `make lint` - Run linting tools
- `make format` - Auto-format code
- `make test` - Run test suite

## Environmental Data

The project extracts environmental predictors from Google Earth Engine:

- **Climate**: WorldClim bioclimatic variables (bio1-bio19)
- **Terrain**: SRTM elevation and slope data
- **Land Use**: MODIS land cover, built surface density
- **Hydrology**: Distance to water bodies

## Spatial Cross-Validation

The project implements proper spatial CV to avoid overfitting:

1. Geographic clustering of occurrence points
2. Spatial block assignment ensuring >900km separation
3. Balanced fold creation with minimum presence requirements
4. No use of coordinates as predictors (prevents cheating)

## Future Work

Areas for ongoing refactoring and improvement:

- [ ] Complete migration of standalone scripts to modules
- [ ] Enhance API with additional endpoints
- [ ] Implement ensemble modeling approaches
- [ ] Add support for additional species
- [ ] Improve visualization capabilities
- [ ] Add comprehensive test coverage
- [ ] Make notebook pure orchestration (no floating code blocks)
- [ ] Create more formal pipelines for HP tuning

**Note**: This project is under active development. Some legacy scripts and notebooks are being refactored into the main `sdm` module structure.