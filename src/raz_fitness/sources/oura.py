"""Oura Ring API v2 client for sleep, activity, and readiness data."""

import json
import logging
from datetime import date

import httpx
from sqlalchemy.orm import Session

from raz_fitness.config import Settings, get_settings
from raz_fitness.db import upsert_record
from raz_fitness.models import OuraActivity, OuraReadiness, OuraSleep
from raz_fitness.utils import yesterday

logger = logging.getLogger(__name__)

BASE_URL = "https://api.ouraring.com/v2/usercollection"
TOKEN_URL = "https://api.ouraring.com/oauth/token"


class OuraClient:
    """Client for the Oura Ring API v2."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.access_token = self.settings.oura_access_token

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}

    def refresh_access_token(self, client: httpx.Client | None = None) -> str:
        """Refresh the OAuth2 access token using the refresh token."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            response = client.post(
                TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self.settings.oura_refresh_token,
                    "client_id": self.settings.oura_client_id,
                    "client_secret": self.settings.oura_client_secret,
                },
            )
            response.raise_for_status()
            data = response.json()
            self.access_token = data["access_token"]
            logger.info("Oura access token refreshed successfully")
            return self.access_token
        finally:
            if should_close:
                client.close()

    def _fetch_paginated(
        self, client: httpx.Client, endpoint: str, params: dict
    ) -> list[dict]:
        """Fetch all pages from a paginated Oura API endpoint."""
        all_data = []
        while True:
            response = client.get(
                f"{BASE_URL}/{endpoint}",
                headers=self._headers(),
                params=params,
            )
            if response.status_code == 401:
                logger.info("Token expired, refreshing...")
                self.refresh_access_token(client)
                response = client.get(
                    f"{BASE_URL}/{endpoint}",
                    headers=self._headers(),
                    params=params,
                )
            response.raise_for_status()
            body = response.json()
            all_data.extend(body.get("data", []))
            next_token = body.get("next_token")
            if not next_token:
                break
            params["next_token"] = next_token
        return all_data

    def fetch_sleep(
        self,
        start_date: date,
        end_date: date,
        client: httpx.Client | None = None,
    ) -> list[dict]:
        """Fetch detailed sleep period data."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            return self._fetch_paginated(
                client,
                "sleep",
                {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            )
        finally:
            if should_close:
                client.close()

    def fetch_daily_activity(
        self,
        start_date: date,
        end_date: date,
        client: httpx.Client | None = None,
    ) -> list[dict]:
        """Fetch daily activity summaries."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            return self._fetch_paginated(
                client,
                "daily_activity",
                {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            )
        finally:
            if should_close:
                client.close()

    def fetch_daily_readiness(
        self,
        start_date: date,
        end_date: date,
        client: httpx.Client | None = None,
    ) -> list[dict]:
        """Fetch daily readiness summaries."""
        should_close = client is None
        client = client or httpx.Client()
        try:
            return self._fetch_paginated(
                client,
                "daily_readiness",
                {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            )
        finally:
            if should_close:
                client.close()


def parse_sleep_record(raw: dict) -> dict:
    """Parse an Oura sleep API response into OuraSleep model fields."""
    return {
        "total_sleep_duration": raw.get("total_sleep_duration"),
        "rem_sleep_duration": raw.get("rem_sleep_duration"),
        "deep_sleep_duration": raw.get("deep_sleep_duration"),
        "light_sleep_duration": raw.get("light_sleep_duration"),
        "awake_time": raw.get("awake_time"),
        "efficiency": raw.get("efficiency"),
        "hr_lowest": raw.get("lowest_heart_rate"),
        "hr_average": raw.get("average_heart_rate"),
        "hrv_average": raw.get("average_hrv"),
        "breath_average": raw.get("average_breath"),
        "temperature_deviation": raw.get("temperature_deviation"),
        "restless_periods": raw.get("restless_periods"),
        "bedtime_start": raw.get("bedtime_start"),
        "bedtime_end": raw.get("bedtime_end"),
        "raw_json": json.dumps(raw),
    }


def parse_activity_record(raw: dict) -> dict:
    """Parse an Oura daily activity API response into OuraActivity model fields."""
    return {
        "score": raw.get("score"),
        "steps": raw.get("steps"),
        "active_calories": raw.get("active_calories"),
        "total_calories": raw.get("total_calories"),
        "sedentary_time": raw.get("sedentary_time"),
        "high_activity_time": raw.get("high_activity_met_minutes"),
        "medium_activity_time": raw.get("medium_activity_met_minutes"),
        "low_activity_time": raw.get("low_activity_met_minutes"),
        "equivalent_walking_distance": raw.get("equivalent_walking_distance"),
        "raw_json": json.dumps(raw),
    }


def parse_readiness_record(raw: dict) -> dict:
    """Parse an Oura daily readiness API response into OuraReadiness model fields."""
    contributors = raw.get("contributors", {})
    return {
        "score": raw.get("score"),
        "temperature_deviation": raw.get("temperature_deviation"),
        "temperature_trend_deviation": raw.get("temperature_trend_deviation"),
        "activity_balance": contributors.get("activity_balance"),
        "body_temperature": contributors.get("body_temperature"),
        "hrv_balance": contributors.get("hrv_balance"),
        "previous_day_activity": contributors.get("previous_day_activity"),
        "previous_night": contributors.get("previous_night"),
        "recovery_index": contributors.get("recovery_index"),
        "resting_heart_rate": contributors.get("resting_heart_rate"),
        "sleep_balance": contributors.get("sleep_balance"),
        "raw_json": json.dumps(raw),
    }


def sync_oura(
    session: Session,
    settings: Settings | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> int:
    """Sync Oura data to the database. Returns total records upserted.

    Defaults to yesterday if no date range is provided.
    """
    client_obj = OuraClient(settings)
    start = start_date or yesterday()
    end = end_date or start
    total = 0

    with httpx.Client() as http:
        # Sleep
        sleep_data = client_obj.fetch_sleep(start, end, http)
        for record in sleep_data:
            day = date.fromisoformat(record["day"])
            parsed = parse_sleep_record(record)
            upsert_record(session, OuraSleep, {"date": day}, parsed)
            total += 1
        logger.info("Oura sleep: %d records", len(sleep_data))

        # Activity
        activity_data = client_obj.fetch_daily_activity(start, end, http)
        for record in activity_data:
            day = date.fromisoformat(record["day"])
            parsed = parse_activity_record(record)
            upsert_record(session, OuraActivity, {"date": day}, parsed)
            total += 1
        logger.info("Oura activity: %d records", len(activity_data))

        # Readiness
        readiness_data = client_obj.fetch_daily_readiness(start, end, http)
        for record in readiness_data:
            day = date.fromisoformat(record["day"])
            parsed = parse_readiness_record(record)
            upsert_record(session, OuraReadiness, {"date": day}, parsed)
            total += 1
        logger.info("Oura readiness: %d records", len(readiness_data))

    return total
