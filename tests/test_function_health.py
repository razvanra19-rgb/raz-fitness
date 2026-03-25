"""Tests for Function Health MCP integration."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import respx

from raz_fitness.config import Settings
from raz_fitness.models import FunctionHealthBiomarker
from raz_fitness.sources.function_health import (
    FunctionHealthClient,
    load_from_json_file,
    parse_biomarker,
    sync_function_health,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture() -> list[dict]:
    return json.loads((FIXTURES / "function_health_biomarkers.json").read_text())


@pytest.fixture()
def biomarker_data():
    return load_fixture()


@pytest.fixture()
def fh_settings():
    return Settings(
        function_health_email="test@example.com",
        function_health_password="testpass",
    )


class TestParseBiomarker:
    def test_parses_all_fields(self, biomarker_data):
        raw = biomarker_data[0]  # LDL Cholesterol
        parsed = parse_biomarker(raw)

        assert parsed["test_date"] == date(2025, 1, 10)
        assert parsed["biomarker_name"] == "LDL Cholesterol"
        assert parsed["value"] == 95.0
        assert parsed["unit"] == "mg/dL"
        assert parsed["reference_range_low"] == 0.0
        assert parsed["reference_range_high"] == 100.0
        assert parsed["status"] == "optimal"
        assert parsed["category"] == "cardiovascular"

    def test_stores_raw_json(self, biomarker_data):
        raw = biomarker_data[0]
        parsed = parse_biomarker(raw)
        assert json.loads(parsed["raw_json"]) == raw

    def test_parses_all_categories(self, biomarker_data):
        categories = set()
        for raw in biomarker_data:
            parsed = parse_biomarker(raw)
            categories.add(parsed["category"])
        assert categories == {"cardiovascular", "metabolic", "hormones", "vitamins", "inflammation"}

    def test_handles_date_object(self):
        raw = {
            "test_date": date(2025, 1, 10),
            "biomarker_name": "Test",
            "value": 1.0,
        }
        parsed = parse_biomarker(raw)
        assert parsed["test_date"] == date(2025, 1, 10)


class TestFunctionHealthClient:
    @respx.mock
    def test_fetch_biomarkers(self, fh_settings, biomarker_data):
        respx.post("http://localhost:3000/mcp").mock(
            return_value=httpx.Response(200, json={"results": biomarker_data})
        )
        client = FunctionHealthClient(fh_settings)
        results = client.fetch_biomarkers()
        assert len(results) == 7

    @respx.mock
    def test_fetch_latest_results(self, fh_settings, biomarker_data):
        respx.post("http://localhost:3000/mcp").mock(
            return_value=httpx.Response(200, json={"data": biomarker_data[:3]})
        )
        client = FunctionHealthClient(fh_settings)
        results = client.fetch_latest_results()
        assert len(results) == 3

    @respx.mock
    def test_custom_base_url(self, fh_settings, biomarker_data):
        respx.post("http://custom:8080/mcp").mock(
            return_value=httpx.Response(200, json={"results": biomarker_data})
        )
        client = FunctionHealthClient(fh_settings, base_url="http://custom:8080")
        results = client.fetch_biomarkers()
        assert len(results) == 7


class TestLoadFromJsonFile:
    def test_loads_valid_file(self, tmp_path, biomarker_data):
        json_file = tmp_path / "biomarkers.json"
        json_file.write_text(json.dumps(biomarker_data))
        result = load_from_json_file(json_file)
        assert len(result) == 7

    def test_nonexistent_file(self, tmp_path):
        result = load_from_json_file(tmp_path / "missing.json")
        assert result == []


class TestSyncFunctionHealth:
    def test_sync_with_provided_data(self, db_session, fh_settings, biomarker_data):
        total = sync_function_health(db_session, fh_settings, biomarker_data=biomarker_data)
        db_session.flush()

        assert total == 7
        assert db_session.query(FunctionHealthBiomarker).count() == 7

        ldl = db_session.query(FunctionHealthBiomarker).filter_by(
            biomarker_name="LDL Cholesterol"
        ).first()
        assert ldl is not None
        assert ldl.value == 95.0
        assert ldl.status == "optimal"

    def test_sync_idempotent(self, db_session, fh_settings, biomarker_data):
        sync_function_health(db_session, fh_settings, biomarker_data=biomarker_data)
        db_session.flush()
        sync_function_health(db_session, fh_settings, biomarker_data=biomarker_data)
        db_session.flush()

        assert db_session.query(FunctionHealthBiomarker).count() == 7

    def test_sync_updates_existing(self, db_session, fh_settings, biomarker_data):
        sync_function_health(db_session, fh_settings, biomarker_data=biomarker_data)
        db_session.flush()

        # Update LDL value
        updated = [d.copy() for d in biomarker_data]
        updated[0]["value"] = 110.0
        updated[0]["status"] = "out_of_range"
        sync_function_health(db_session, fh_settings, biomarker_data=updated)
        db_session.flush()

        ldl = db_session.query(FunctionHealthBiomarker).filter_by(
            biomarker_name="LDL Cholesterol"
        ).first()
        assert ldl.value == 110.0
        assert ldl.status == "out_of_range"

    def test_sync_skips_invalid_records(self, db_session, fh_settings):
        data = [
            {"value": 1.0},  # Missing both test_date and biomarker_name
            {"test_date": "2025-01-10", "biomarker_name": "Valid", "value": 1.0},
        ]
        total = sync_function_health(db_session, fh_settings, biomarker_data=data)
        db_session.flush()
        assert total == 1

    @respx.mock
    def test_sync_via_mcp(self, db_session, fh_settings, biomarker_data):
        respx.post("http://localhost:3000/mcp").mock(
            return_value=httpx.Response(200, json={"results": biomarker_data})
        )
        total = sync_function_health(db_session, fh_settings)
        db_session.flush()
        assert total == 7

    @respx.mock
    def test_sync_mcp_unavailable_falls_back(self, db_session, fh_settings):
        respx.post("http://localhost:3000/mcp").mock(side_effect=httpx.ConnectError("refused"))

        with patch(
            "raz_fitness.sources.function_health.load_from_json_file",
            return_value=[],
        ):
            total = sync_function_health(db_session, fh_settings)
        assert total == 0

    def test_sync_empty_data(self, db_session, fh_settings):
        total = sync_function_health(db_session, fh_settings, biomarker_data=[])
        assert total == 0
