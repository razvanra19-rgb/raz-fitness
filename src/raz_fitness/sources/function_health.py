"""Function Health integration for blood work biomarker data.

Uses the community function-health-mcp server for programmatic access.
Falls back to JSON file import for environments where the MCP server isn't available.
"""

import json
import logging
import time
from datetime import date
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from raz_fitness.config import Settings, get_settings
from raz_fitness.db import upsert_record
from raz_fitness.models import FunctionHealthBiomarker

logger = logging.getLogger(__name__)

MCP_BASE_URL = "http://localhost:3000"  # Default MCP server URL
RATE_LIMIT_DELAY = 0.25  # 250ms between API calls


class FunctionHealthClient:
    """Client for the Function Health MCP server."""

    def __init__(self, settings: Settings | None = None, base_url: str | None = None):
        self.settings = settings or get_settings()
        self.base_url = base_url or MCP_BASE_URL

    def fetch_biomarkers(self, client: httpx.Client | None = None) -> list[dict]:
        """Fetch all biomarker results from the MCP server."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            response = client.post(
                f"{self.base_url}/mcp",
                json={"method": "get_biomarkers", "params": {}},
            )
            response.raise_for_status()
            data = response.json()
            return data.get("results", data.get("data", []))
        finally:
            if should_close:
                client.close()

    def fetch_latest_results(self, client: httpx.Client | None = None) -> list[dict]:
        """Fetch the most recent blood work panel."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            response = client.post(
                f"{self.base_url}/mcp",
                json={"method": "get_latest_results", "params": {}},
            )
            response.raise_for_status()
            data = response.json()
            time.sleep(RATE_LIMIT_DELAY)
            return data.get("results", data.get("data", []))
        finally:
            if should_close:
                client.close()


def parse_biomarker(raw: dict) -> dict:
    """Parse a biomarker dict into FunctionHealthBiomarker model fields."""
    raw_json = json.dumps(raw, default=str)
    return {
        "test_date": (
            date.fromisoformat(raw["test_date"])
            if isinstance(raw.get("test_date"), str)
            else raw.get("test_date")
        ),
        "biomarker_name": raw["biomarker_name"],
        "value": raw.get("value"),
        "unit": raw.get("unit"),
        "reference_range_low": raw.get("reference_range_low"),
        "reference_range_high": raw.get("reference_range_high"),
        "status": raw.get("status"),
        "category": raw.get("category"),
        "raw_json": raw_json,
    }


def load_from_json_file(file_path: Path) -> list[dict]:
    """Load biomarker data from a local JSON file (fallback method)."""
    if not file_path.exists():
        return []
    with open(file_path) as f:
        return json.load(f)


def sync_function_health(
    session: Session,
    settings: Settings | None = None,
    biomarker_data: list[dict] | None = None,
) -> int:
    """Sync Function Health biomarker data to the database.

    Args:
        session: Database session.
        settings: App settings.
        biomarker_data: Pre-loaded data (for testing or JSON file import).
            If None, will attempt to fetch from MCP server.

    Returns:
        Number of records upserted.
    """
    settings = settings or get_settings()
    total = 0

    if biomarker_data is None:
        try:
            client = FunctionHealthClient(settings)
            biomarker_data = client.fetch_biomarkers()
        except (httpx.ConnectError, httpx.HTTPStatusError) as e:
            logger.warning("Function Health MCP server unavailable: %s", e)
            # Try fallback JSON file
            json_path = Path("data/function_health_latest.json")
            biomarker_data = load_from_json_file(json_path)
            if not biomarker_data:
                logger.info("No Function Health data available")
                return 0

    for raw in biomarker_data:
        try:
            parsed = parse_biomarker(raw)
            lookup = {
                "test_date": parsed.pop("test_date"),
                "biomarker_name": parsed.pop("biomarker_name"),
            }
            upsert_record(session, FunctionHealthBiomarker, lookup, parsed)
            total += 1
        except (KeyError, ValueError) as e:
            logger.warning("Skipping invalid biomarker record: %s", e)
            continue

    logger.info("Function Health: %d biomarkers synced", total)
    return total
