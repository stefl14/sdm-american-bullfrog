#!/usr/bin/env python3
"""
GBIF API Client

Centralized client for GBIF API interactions to eliminate code duplication
and provide a consistent interface for downloading and processing GBIF data.
"""

import os
import zipfile
from pathlib import Path
from typing import Any

import click
import requests
from dotenv import load_dotenv
from requests.auth import HTTPBasicAuth

from ..common.constants import (
    BYTES_TO_MB,
    DEFAULT_DATA_DIR,
    DEFAULT_DOWNLOAD_CHUNK_SIZE,
    GBIF_DOWNLOAD_ENDPOINT,
    GBIF_REGISTRATION_URL,
)

load_dotenv()


class GBIFClient:
    """Centralized GBIF API client to eliminate code duplication."""

    def __init__(self) -> None:
        """Initialize the GBIF client with credentials from environment."""
        self.username, self.password, self.email = self._get_credentials()

    def _get_credentials(self) -> tuple[str, str, str]:
        """Get GBIF credentials from environment variables.

        Returns:
            Tuple containing (username, password, email) from environment.

        Raises:
            click.ClickException: If any required credentials are missing.
        """
        username = os.getenv("GBIF_USERNAME")
        password = os.getenv("GBIF_PASSWORD")
        email = os.getenv("GBIF_EMAIL")

        if not all([username, password, email]):
            click.echo("❌ GBIF credentials not found!")
            click.echo("Please create a .env file with:")
            click.echo("  GBIF_USERNAME=your_username")
            click.echo("  GBIF_PASSWORD=your_password")
            click.echo("  GBIF_EMAIL=your_email")
            click.echo(f"\nRegister at: {GBIF_REGISTRATION_URL}")
            raise click.ClickException("Missing GBIF credentials")

        # All values are checked to be not None above
        assert username is not None and password is not None and email is not None
        return username, password, email

    def submit_download_request(self, query: dict[str, Any]) -> str:
        """Submit download request to GBIF API.

        Args:
            query: GBIF download query dictionary.

        Returns:
            Download key string for tracking the request.

        Raises:
            Exception: If the API request fails or returns an error.
        """
        url = f"{GBIF_DOWNLOAD_ENDPOINT}/request"
        headers = {"Content-Type": "application/json"}

        try:
            response = requests.post(
                url,
                json=query,
                auth=HTTPBasicAuth(self.username, self.password),
                headers=headers,
            )

            if response.status_code == 201:
                return response.text.strip()
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to submit download request: {e}") from e

    def check_download_status(self, download_key: str) -> dict[str, Any] | None:
        """Check status of GBIF download.

        Args:
            download_key: Unique identifier for the download request.

        Returns:
            Dictionary with download status information, or None if request fails.
        """
        url = f"{GBIF_DOWNLOAD_ENDPOINT}/{download_key}"

        try:
            response = requests.get(url)
            if response.status_code == 200:
                data: dict[str, Any] = response.json()
                return data
            else:
                return None
        except Exception:
            return None

    def download_and_extract(
        self, download_link: str, download_key: str, descriptive_filename: str
    ) -> Path:
        """Download and extract GBIF data file.

        Args:
            download_link: URL to download the data file.
            download_key: Download key for naming the file.
            descriptive_filename: Descriptive filename (e.g., 'american_bullfrog_global').

        Returns:
            Path to the extracted CSV file.

        Raises:
            Exception: If no CSV file found in the download.
        """
        data_dir = Path(DEFAULT_DATA_DIR)
        data_dir.mkdir(exist_ok=True)

        # Use descriptive filename with original download key for traceability
        zip_filename = data_dir / f"{descriptive_filename}_{download_key}.zip"
        csv_filename = data_dir / f"{descriptive_filename}.csv"

        # Also create a symlink with the original download key for backward compatibility
        original_filename = data_dir / f"{download_key}.csv"

        # Check if we already have this exact download (idempotence)
        if (
            csv_filename.exists()
            and not csv_filename.is_symlink()
            and zip_filename.exists()
        ):
            click.echo(f"✅ Data already downloaded: {csv_filename}")
            # Ensure symlink exists for backward compatibility
            if not original_filename.exists():
                original_filename.symlink_to(csv_filename.name)
                click.echo(
                    f"🔗 Symlink created: {original_filename.name} -> {csv_filename.name}"
                )
            file_size = csv_filename.stat().st_size / BYTES_TO_MB
            click.echo(f"📊 File size: {file_size:.1f} MB")
            return csv_filename

        click.echo(f"📥 Downloading to {zip_filename}...")

        # Download file
        response = requests.get(download_link, stream=True)
        response.raise_for_status()

        with open(zip_filename, "wb") as f:
            for chunk in response.iter_content(chunk_size=DEFAULT_DOWNLOAD_CHUNK_SIZE):
                f.write(chunk)

        # Extract CSV
        with zipfile.ZipFile(zip_filename, "r") as zip_ref:
            csv_files = [f for f in zip_ref.namelist() if f.endswith(".csv")]
            if csv_files:
                csv_file = csv_files[0]
                zip_ref.extract(csv_file, data_dir)

                extracted_path = data_dir / csv_file

                # Clean up target filename if it exists (could be a broken symlink)
                if csv_filename.exists() or csv_filename.is_symlink():
                    csv_filename.unlink()

                extracted_path.rename(csv_filename)

                # Create symlink with original download key for backward compatibility
                if original_filename.exists() or original_filename.is_symlink():
                    original_filename.unlink()
                original_filename.symlink_to(csv_filename.name)

                click.echo(f"✅ Data saved to: {csv_filename}")
                click.echo(
                    f"🔗 Symlink created: {original_filename.name} -> {csv_filename.name}"
                )

                # Get file size from the actual file, not through potential symlinks
                try:
                    file_size = csv_filename.stat().st_size / BYTES_TO_MB
                    click.echo(f"📊 File size: {file_size:.1f} MB")
                except OSError as e:
                    click.echo(f"⚠️  Could not get file size: {e}")
                    # Try to get size without following symlinks
                    file_size = csv_filename.lstat().st_size / BYTES_TO_MB
                    click.echo(f"📊 File size: {file_size:.1f} MB")

                return csv_filename

        raise Exception("No CSV file found in download")

    @property
    def credentials(self) -> tuple[str, str, str]:
        """Get the client credentials.

        Returns:
            Tuple of (username, password, email).
        """
        return self.username, self.password, self.email
