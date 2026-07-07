"""Integration tests for weekly_health_report.py — runs against real Snowflake.

Run with:
    pytest python/tests/test_weekly_health_report_integration.py -m integration -v

These tests skip gracefully if Snowflake tables do not exist yet.
Run dbt run first to create the required tables.
"""

import json
import os

import pytest

REQUIRED_TABLES = [
    "FCT_CUSTOMER_CHURN_RISK",
    "FCT_CUSTOMER_LIFETIME_VALUE",
    "FCT_COHORT_RETENTION",
]


def _tables_exist() -> bool:
    """Check if all required tables exist in Snowflake."""
    try:
        from python.utils.snowflake_conn import execute_query

        for table in REQUIRED_TABLES:
            rows = execute_query(f"""
                SELECT COUNT(*) as cnt
                FROM information_schema.tables
                WHERE table_schema = 'DBT_DEV_MARTS'
                AND table_name = '{table}'
                """)
            if rows[0]["cnt"] == 0:
                return False
        return True
    except Exception:
        return False


def _skip_if_tables_missing() -> None:
    """Skip test if any required table does not exist in Snowflake."""
    if not _tables_exist():
        pytest.skip(
            f"One or more required tables missing in Snowflake: {REQUIRED_TABLES}. "
            "Run: dbt run to create all mart tables."
        )


@pytest.mark.integration
class TestWeeklyHealthReportIntegration:
    def test_all_tables_exist(self) -> None:
        """Verify all 3 required mart tables exist in Snowflake."""
        _skip_if_tables_missing()
        from python.utils.snowflake_conn import execute_query

        for table in REQUIRED_TABLES:
            rows = execute_query(f"""
                SELECT COUNT(*) as cnt
                FROM information_schema.tables
                WHERE table_schema = 'DBT_DEV_MARTS'
                AND table_name = '{table}'
                """)
            assert rows[0]["cnt"] > 0, f"{table} does not exist in Snowflake"

    def test_churn_risk_counts_from_snowflake(self) -> None:
        """Verify churn risk counts are fetched correctly from real Snowflake."""
        _skip_if_tables_missing()
        from python.transformation.weekly_health_report import fetch_churn_risk_counts

        result = fetch_churn_risk_counts()
        assert "high_risk_count" in result
        assert "medium_risk_count" in result
        assert "low_risk_count" in result
        total = (
            result["high_risk_count"]
            + result["medium_risk_count"]
            + result["low_risk_count"]
        )
        assert total > 0, "No customers found in churn risk table"

    def test_avg_lifetime_value_from_snowflake(self) -> None:
        """Verify average lifetime value is fetched from real Snowflake."""
        _skip_if_tables_missing()
        from python.transformation.weekly_health_report import fetch_avg_lifetime_value

        result = fetch_avg_lifetime_value()
        assert result > 0, "Average lifetime value should be greater than 0"

    def test_retention_rate_from_snowflake(self) -> None:
        """Verify latest retention rate is fetched from real Snowflake."""
        _skip_if_tables_missing()
        from python.transformation.weekly_health_report import (
            fetch_latest_retention_rate,
        )

        result = fetch_latest_retention_rate()
        assert 0 <= result <= 100, f"Retention rate {result} is outside 0-100 range"

    def test_full_report_json_created(self, tmp_path) -> None:
        """Run full report pipeline against real Snowflake and verify JSON."""
        _skip_if_tables_missing()
        from python.transformation.weekly_health_report import run_report

        output = str(tmp_path / "weekly_health_report.json")
        result = run_report(output_path=output)

        assert os.path.exists(result), "JSON file was not created"

        with open(result, encoding="utf-8") as f:
            report = json.load(f)

        assert "high_risk_count" in report
        assert "medium_risk_count" in report
        assert "low_risk_count" in report
        assert "avg_lifetime_value" in report
        assert "latest_retention_rate" in report
        assert report["avg_lifetime_value"] > 0
