"""Integration tests for mart quality runner — requires real Snowflake connection."""

import pytest

from python.transformation.run_mart_quality import run_quality_checks


@pytest.mark.integration
def test_all_mart_tables_healthy():
    """Connects to real Snowflake and verifies all 11 mart tables pass quality checks."""
    result = run_quality_checks(schema="DBT_DEV_MARTS")
    assert result is True
