#!/usr/bin/env python
"""Test script for the Bullfrog SDM prediction API."""

import json
import time
from typing import Dict, Any

import requests


def test_api(base_url: str = "http://localhost:8000") -> None:
    """Test the API endpoints with various coordinates.

    Args:
        base_url: Base URL of the API server.
    """
    print(f"Testing API at {base_url}")
    print("=" * 50)

    # Test health endpoint
    print("\n1. Testing health endpoint...")
    try:
        response = requests.get(f"{base_url}/health")
        print(f"   Status: {response.status_code}")
        if response.status_code == 200:
            health = response.json()
            print(f"   Model loaded: {health['model_loaded']}")
            print(f"   Data loaded: {health['data_loaded']}")
            print(f"   Message: {health['message']}")
        else:
            print(f"   Error: {response.text}")
    except requests.ConnectionError:
        print("   ERROR: Cannot connect to API. Is the server running?")
        print("   Start the server with: make api")
        return

    # Test cases
    test_cases = [
        {
            "name": "Valid US coordinate (Nebraska)",
            "data": {"latitude": 41.5, "longitude": -99.8},
            "expect_success": True,
        },
        {
            "name": "Valid US coordinate (Colorado)",
            "data": {"latitude": 39.7392, "longitude": -104.9903},
            "expect_success": True,
        },
        {
            "name": "Valid US coordinate (California)",
            "data": {"latitude": 37.7749, "longitude": -122.4194},
            "expect_success": True,
        },
        {
            "name": "Outside US boundary (London, UK)",
            "data": {"latitude": 51.5074, "longitude": -0.1276},
            "expect_success": False,
        },
        {
            "name": "Outside US boundary (Mexico City)",
            "data": {"latitude": 19.4326, "longitude": -99.1332},
            "expect_success": False,
        },
        {
            "name": "Invalid latitude",
            "data": {"latitude": 91.0, "longitude": -100.0},
            "expect_success": False,
        },
    ]

    # Test prediction endpoint
    print("\n2. Testing prediction endpoint...")
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n   Test {i}: {test_case['name']}")
        print(
            f"   Coordinates: lat={test_case['data']['latitude']}, lon={test_case['data']['longitude']}"
        )

        try:
            response = requests.post(
                f"{base_url}/predict",
                json=test_case["data"],
                headers={"Content-Type": "application/json"},
            )

            print(f"   Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print(
                    f"   Prediction: {result['prediction']} ({'suitable' if result['prediction'] == 1 else 'unsuitable'})"
                )
                print(f"   Probability: {result['probability']:.4f}")
                print(f"   Confidence: {result['confidence']}")

                if not test_case["expect_success"]:
                    print("   ⚠️  WARNING: Expected failure but got success")
            else:
                error = response.json()
                print(f"   Error: {error.get('error', 'Unknown error')}")
                if "code" in error:
                    print(f"   Code: {error['code']}")

                if test_case["expect_success"]:
                    print("   ⚠️  WARNING: Expected success but got failure")

        except Exception as e:
            print(f"   ERROR: {e}")

        # Small delay between requests
        time.sleep(0.5)

    print("\n" + "=" * 50)
    print("API testing complete!")


if __name__ == "__main__":
    import sys

    # Allow custom base URL
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
    test_api(base_url)
