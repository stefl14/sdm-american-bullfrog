#!/usr/bin/env python3
"""
GBIF Species Data Download Tool

Unified tool for downloading target species and background amphibian data from GBIF.
Supports target-only or target+background download modes.
Defaults to United States but supports any country.
"""

import json
import logging
import time
from pathlib import Path
from typing import Any

import click

from ..common.constants import (
    AMERICAN_BULLFROG_TAXON_KEY,
    AMPHIBIAN_ORDER_ANURA,
    AMPHIBIAN_ORDER_CAUDATA,
    AMPHIBIAN_ORDER_GYMNOPHIONA,
    BYTES_TO_MB,
    DEFAULT_DOWNLOAD_TIMEOUT,
    GBIF_WEB_BASE_URL,
)
from .api_client import GBIFClient

logger = logging.getLogger(__name__)

DEFAULT_SPECIES = "Lithobates catesbeianus"
DEFAULT_TAXON_KEY = AMERICAN_BULLFROG_TAXON_KEY
DEFAULT_COUNTRY = "US"


def _generate_descriptive_filename(
    species: str,
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    data_type: str = "target",
) -> str:
    """Generate descriptive filename based on parameters.

    Args:
        species: Species name.
        country: Country code or None for global.
        year_from: Start year or None.
        year_to: End year or None.
        data_type: Either "target" or "background".

    Returns:
        Descriptive filename without extension.
    """
    parts = []

    if data_type == "background":
        parts.append("amphibians_background")
    else:
        # Convert species name to filename format
        species_name = species.replace(" ", "_").lower()
        parts.append(species_name)

    # Add location
    location = country.lower() if country else "global"
    parts.append(location)

    # Add year range if specified
    if year_from or year_to:
        year_part = f"{year_from or 'all'}-{year_to or 'all'}"
        parts.append(year_part)

    return "_".join(parts)


def create_target_species_query(
    taxon_key: int,
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    username: str,
    email: str,
    require_coordinates: bool = True,
    exclude_issues: bool = True,
) -> dict[str, Any]:
    """Create GBIF download query for target species.

    Args:
        taxon_key: GBIF taxon key for the species.
        country: ISO country code (e.g., 'US'). None for global.
        year_from: Start year for temporal filtering. None for no limit.
        year_to: End year for temporal filtering. None for no limit.
        username: GBIF username for the download request.
        email: Email address for notifications.
        require_coordinates: Whether to require coordinate data.
        exclude_issues: Whether to exclude records with geospatial issues.

    Returns:
        Dictionary containing the GBIF download query in API format.
    """
    predicates = [
        {"type": "equals", "key": "TAXON_KEY", "value": taxon_key},
        {"type": "equals", "key": "OCCURRENCE_STATUS", "value": "PRESENT"},
    ]

    if require_coordinates:
        predicates.append({"type": "equals", "key": "HAS_COORDINATE", "value": True})

    if exclude_issues:
        predicates.append(
            {"type": "equals", "key": "HAS_GEOSPATIAL_ISSUE", "value": False}
        )

    if country:
        predicates.append({"type": "equals", "key": "COUNTRY", "value": country})

    if year_from:
        predicates.append(
            {"type": "greaterThanOrEquals", "key": "YEAR", "value": year_from}
        )

    if year_to:
        predicates.append({"type": "lessThanOrEquals", "key": "YEAR", "value": year_to})

    return {
        "creator": username,
        "notification_address": [email],
        "sendNotification": True,
        "format": "SIMPLE_CSV",
        "predicate": {"type": "and", "predicates": predicates},
    }


def create_background_amphibian_query(
    exclude_taxon_key: int,
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    username: str,
    email: str,
) -> dict[str, Any]:
    """Create GBIF download query for background amphibians excluding target species.

    Args:
        exclude_taxon_key: GBIF taxon key of species to exclude.
        country: ISO country code (e.g., 'US'). None for global.
        year_from: Start year for temporal filtering. None for no limit.
        year_to: End year for temporal filtering. None for no limit.
        username: GBIF username for the download request.
        email: Email address for notifications.

    Returns:
        Dictionary containing the GBIF download query in API format.
    """
    # Create OR predicate for amphibian orders
    amphibian_orders = [
        AMPHIBIAN_ORDER_ANURA,  # Frogs and toads
        AMPHIBIAN_ORDER_CAUDATA,  # Salamanders and newts
        AMPHIBIAN_ORDER_GYMNOPHIONA,  # Caecilians
    ]

    order_predicates = [
        {"type": "equals", "key": "TAXON_KEY", "value": order_key}
        for order_key in amphibian_orders
    ]

    predicates = [
        {"type": "or", "predicates": order_predicates},
        {"type": "equals", "key": "HAS_COORDINATE", "value": True},
        {"type": "equals", "key": "HAS_GEOSPATIAL_ISSUE", "value": False},
        {"type": "equals", "key": "OCCURRENCE_STATUS", "value": "PRESENT"},
    ]

    # Exclude the target species
    if exclude_taxon_key:
        predicates.append(
            {
                "type": "not",
                "predicate": {
                    "type": "equals",
                    "key": "TAXON_KEY",
                    "value": exclude_taxon_key,
                },
            }
        )

    if country:
        predicates.append({"type": "equals", "key": "COUNTRY", "value": country})

    if year_from:
        predicates.append(
            {"type": "greaterThanOrEquals", "key": "YEAR", "value": year_from}
        )

    if year_to:
        predicates.append({"type": "lessThanOrEquals", "key": "YEAR", "value": year_to})

    return {
        "creator": username,
        "notification_address": [email],
        "sendNotification": True,
        "format": "SIMPLE_CSV",
        "predicate": {"type": "and", "predicates": predicates},
    }


@click.command()
@click.option(
    "--species", "-s", default=DEFAULT_SPECIES, help="Target species scientific name"
)
@click.option(
    "--taxon-key",
    "-t",
    default=DEFAULT_TAXON_KEY,
    help="GBIF taxon key for target species",
)
@click.option(
    "--country",
    "-c",
    default=DEFAULT_COUNTRY,
    help="ISO country code (e.g., US, CA, MX). Leave empty for global.",
)
@click.option("--year-from", type=int, default=2000, help="Start year (e.g., 2000)")
@click.option("--year-to", type=int, help="End year (e.g., 2024)")
@click.option("--no-coords", is_flag=True, help="Include records without coordinates")
@click.option(
    "--with-issues", is_flag=True, help="Include records with geospatial issues"
)
@click.option(
    "--with-background",
    is_flag=True,
    default=True,
    help="Also download background amphibian data (excluding target species)",
)
@click.option("--wait/--no-wait", default=True, help="Wait for download to complete")
@click.option(
    "--timeout",
    default=DEFAULT_DOWNLOAD_TIMEOUT,
    help="Timeout in seconds (default: 30 minutes)",
)
def main(
    species: str,
    taxon_key: int,
    country: str,
    year_from: int | None,
    year_to: int | None,
    no_coords: bool,
    with_issues: bool,
    with_background: bool,
    wait: bool,
    timeout: int,
) -> None:
    """
    Download raw species occurrence data from GBIF with optional background data.
    Supports target-only or target+background download modes.
    Defaults to United States but supports any country.

    Examples:
        # Target species only (default)
        python -m src.gbif.download

        # Target species + background amphibians
        python -m src.gbif.download --with-background

        # Custom parameters with background
        python -m src.gbif.download --with-background --country CA --year-from 2010
    """
    click.echo("🐸 GBIF Unified Data Download Tool")
    click.echo("=" * 45)

    mode = "Target + Background" if with_background else "Target Only"
    click.echo(f"Mode: {mode}")

    try:
        client = GBIFClient()
    except click.ClickException:
        return

    username, _, email = client.credentials

    # Convert empty country to None for global search
    country_filter = country if country else None

    # Show configuration
    location = country_filter or "Global"
    click.echo(f"Target Species: {species}")
    click.echo(f"Location: {location}")
    click.echo(f"Years: {year_from or 'all'} - {year_to or 'all'}")
    click.echo(f"Coordinates required: {not no_coords}")
    click.echo(f"Exclude geospatial issues: {not with_issues}")

    try:
        # Download target species
        target_file = _download_target_species(
            client,
            species,
            taxon_key,
            country_filter,
            year_from,
            year_to,
            username,
            email,
            not no_coords,
            not with_issues,
            wait,
            timeout,
        )

        if not target_file:
            click.echo("❌ Failed to download target species data")
            return

        # Download background data if requested
        background_file = None
        if with_background:
            background_file = _download_background_amphibians(
                client,
                taxon_key,
                country_filter,
                year_from,
                year_to,
                username,
                email,
                wait,
                timeout,
            )

            if not background_file:
                click.echo("❌ Failed to download background data")
                return

        # Final summary
        click.echo("\n✨ Download Complete!")
        click.echo(f"Target species data: {target_file}")
        if background_file:
            click.echo(f"Background data: {background_file}")

    except Exception as e:
        click.echo(f"❌ Error: {e}")
        logger.exception("Download failed")


def _download_target_species(
    client: GBIFClient,
    species: str,
    taxon_key: int,
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    username: str,
    email: str,
    require_coordinates: bool,
    exclude_issues: bool,
    wait: bool,
    timeout: int,
) -> Path | None:
    """Download target species data."""
    # Generate descriptive filename first
    descriptive_name = _generate_descriptive_filename(
        species, country, year_from, year_to, "target"
    )

    # Check if file already exists
    data_dir = Path("data")
    csv_filename = data_dir / f"{descriptive_name}.csv"

    if csv_filename.exists():
        click.echo(f"✅ Target species data already exists: {csv_filename}")
        file_size = csv_filename.stat().st_size / BYTES_TO_MB
        click.echo(f"📊 File size: {file_size:.1f} MB")
        return csv_filename

    click.echo("\n📤 Downloading target species data...")

    query = create_target_species_query(
        taxon_key,
        country,
        year_from,
        year_to,
        username,
        email,
        require_coordinates,
        exclude_issues,
    )

    _save_metadata(species, query, country, year_from, year_to, "target")

    try:
        download_key = client.submit_download_request(query)
        click.echo(f"✅ Target species request: {download_key}")
        click.echo(
            f"🔗 Track at: {GBIF_WEB_BASE_URL}/occurrence/download/{download_key}"
        )

        if not wait:
            click.echo("📧 You'll receive an email when ready")
            return None

        return _wait_and_download(
            client, download_key, timeout, descriptive_name, "target"
        )

    except Exception as e:
        logger.exception(f"Failed to download target species: {e}")
        return None


def _download_background_amphibians(
    client: GBIFClient,
    exclude_taxon_key: int,
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    username: str,
    email: str,
    wait: bool,
    timeout: int,
) -> Path | None:
    """Download background amphibian data."""
    # Generate descriptive filename first
    descriptive_name = _generate_descriptive_filename(
        "amphibians", country, year_from, year_to, "background"
    )

    # Check if file already exists
    data_dir = Path("data")
    csv_filename = data_dir / f"{descriptive_name}.csv"

    if csv_filename.exists():
        click.echo(f"✅ Background amphibian data already exists: {csv_filename}")
        file_size = csv_filename.stat().st_size / BYTES_TO_MB
        click.echo(f"📊 File size: {file_size:.1f} MB")
        return csv_filename

    click.echo("\n📤 Downloading background amphibian data...")

    query = create_background_amphibian_query(
        exclude_taxon_key, country, year_from, year_to, username, email
    )

    background_species = f"amphibians_excluding_{exclude_taxon_key}"
    _save_metadata(background_species, query, country, year_from, year_to, "background")

    try:
        download_key = client.submit_download_request(query)
        click.echo(f"✅ Background data request: {download_key}")
        click.echo(
            f"🔗 Track at: {GBIF_WEB_BASE_URL}/occurrence/download/{download_key}"
        )

        if not wait:
            click.echo("📧 You'll receive an email when ready")
            return None

        return _wait_and_download(
            client, download_key, timeout, descriptive_name, "background"
        )

    except Exception as e:
        logger.exception(f"Failed to download background data: {e}")
        return None


def _save_metadata(
    species: str,
    query: dict[str, Any],
    country: str | None,
    year_from: int | None,
    year_to: int | None,
    data_type: str,
) -> None:
    """Save download metadata for tracking."""
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    metadata = {
        "species": species,
        "data_type": data_type,
        "country": country or "global",
        "year_from": year_from,
        "year_to": year_to,
        "query": query,
        "submitted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    metadata_file = data_dir / f"metadata_{data_type}_{int(time.time())}.json"
    with open(metadata_file, "w") as f:
        json.dump(metadata, f, indent=2)


def _wait_and_download(
    client: GBIFClient,
    download_key: str,
    timeout: int,
    descriptive_name: str,
    data_type: str = "target",
) -> Path | None:
    """Wait for download completion and download file."""
    click.echo(f"\n⏳ Waiting for {data_type} data processing...")

    start_time = time.time()
    check_interval = 30

    while (time.time() - start_time) < timeout:
        status_data = client.check_download_status(download_key)

        if not status_data:
            time.sleep(check_interval)
            continue

        status = status_data.get("status")

        if status == "SUCCEEDED":
            records = status_data.get("totalRecords", 0)
            link = status_data.get("downloadLink")

            click.echo(f"\n🎉 {data_type.title()} data ready! Records: {records:,}")

            if not link:
                click.echo("❌ No download link available")
                return None

            return client.download_and_extract(link, download_key, descriptive_name)

        elif status == "FAILED":
            click.echo(f"❌ {data_type.title()} download failed!")
            return None

        elif status in ["PREPARING", "RUNNING"]:
            elapsed = int(time.time() - start_time)
            click.echo(f"⏳ {data_type.title()} status: {status} (elapsed: {elapsed}s)")

        time.sleep(check_interval)

    click.echo(f"⏰ {data_type.title()} download timeout reached")
    return None


if __name__ == "__main__":
    main()
