.PHONY: help install dev-install clean lint format typecheck test
.PHONY: download filter background check-amphibians analysis main api-dev api-prod
.PHONY: usa-spatial-folds usa-autocorr-analysis usa-proper-models usa-response-curves usa-visualize-folds usa-full-pipeline
.PHONY: spatial-cv extract-env extract-env-clean extract-env-grid extract-env-grid-clean extract-env-multi
.DEFAULT_GOAL := help

help: ## Show this help message
	@echo "NatureMetrics Development Commands"
	@echo "=================================="
	@echo ""
	@echo "Development:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST) | grep -E "(install|clean|lint|format|typecheck|test)"
	@echo ""
	@echo "Scripts:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST) | grep -E "(download|filter|background|check|analysis|main|api)" | grep -v "download-bullfrog" | grep -v "filter-bullfrog"
	@echo ""
	@echo "American Bullfrog Commands:"
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST) | grep -E "(download-bullfrog|filter-bullfrog)"
	@echo "  make download-bullfrog                  # Download American Bullfrog + background data"
	@echo ""

install: ## Install project dependencies
	uv sync

dev-install: ## Install project with development dependencies
	uv sync --dev

clean: ## Clean up temporary files and caches
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name ".coverage" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +

lint: ## Run all linting tools
	uv run ruff check .
	uv run mypy .
	uv run black --check .

format: ## Format code with black and ruff
	uv run black .
	uv run ruff format .
	uv run ruff check --fix .

typecheck: ## Run mypy type checking
	uv run mypy .

test: ## Run all tests with pytest
	uv run pytest

# Project Scripts

main: ## Run main script
	uv run python main.py

api: ## Run Bullfrog SDM prediction API server
	uv run python run_api.py

api-dev: ## Run FastAPI development server (deprecated - use 'make api' instead)
	uv run uvicorn sdm.api.main:app --reload --host 0.0.0.0 --port 8000

api-prod: ## Run FastAPI production server (deprecated - use 'make api' instead)
	uv run uvicorn sdm.api.main:app --host 0.0.0.0 --port 8000


# American Bullfrog specific commands
download-bullfrog: ## Download American Bullfrog data (both presence and background amphibians)
	uv run python -m sdm.gbif.download --species "Lithobates catesbeianus" --country US --year-from 2000 --with-background