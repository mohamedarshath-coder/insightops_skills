"""Integration tests for export_churn_risk.py — runs against real Snowflake.

Run with:
    pytest python/tests/test_export_churn_risk_integration.py -m integration -v

These tests skip gracefully if the Snowflake table does not exist yet.
Run dbt run --select fct_customer_churn_risk first to create the table.
"""

import csv
import os

import pytest


def _table_exists() -> bool:
    """Check if FCT_CUSTOMER_CHURN_RISK exists in Snowflake."""
    try:
        from python.utils.snowflake_conn import execute_query

        rows = execute_query("""
            SELECT COUNT(*) as cnt
            FROM information_schema.tables
            WHERE table_schema = 'DBT_DEV_MARTS'
            AND table_name = 'FCT_CUSTOMER_CHURN_RISK'
            """)
        return rows[0]["cnt"] > 0
    except Exception:
        return False


def _skip_if_table_missing():
    """Skip test if table does not exist in Snowflake."""
    if not _table_exists():
        pytest.skip(
            "FCT_CUSTOMER_CHURN_RISK not found in Snowflake. "
            "Run: dbt run --select fct_customer_churn_risk"
        )


@pytest.mark.integration
class TestExportChurnRiskIntegration:
    def test_table_exists_and_has_data(self) -> None:
        """Verify fct_customer_churn_risk table has real data in Snowflake."""
        _skip_if_table_missing()
        from python.utils.snowflake_conn import execute_query

        rows = execute_query(
            "SELECT COUNT(*) as cnt FROM DBT_DEV_MARTS.FCT_CUSTOMER_CHURN_RISK"
        )
        assert rows[0]["cnt"] > 0, "fct_customer_churn_risk table is empty"

    def test_risk_tiers_are_valid(self) -> None:
        """Verify only valid risk tiers exist in the table."""
        _skip_if_table_missing()
        from python.utils.snowflake_conn import execute_query

        rows = execute_query("""
            SELECT DISTINCT risk_tier
            FROM DBT_DEV_MARTS.FCT_CUSTOMER_CHURN_RISK
            """)
        valid_tiers = {"High Risk", "Medium Risk", "Low Risk"}
        actual_tiers = {r["risk_tier"] for r in rows}
        assert actual_tiers.issubset(
            valid_tiers
        ), f"Unexpected tiers found: {actual_tiers - valid_tiers}"

    def test_no_null_customer_ids(self) -> None:
        """Verify no null customer_ids in real Snowflake table."""
        _skip_if_table_missing()
        from python.utils.snowflake_conn import execute_query

        rows = execute_query("""
            SELECT COUNT(*) as cnt
            FROM DBT_DEV_MARTS.FCT_CUSTOMER_CHURN_RISK
            WHERE customer_id IS NULL
            """)
        assert rows[0]["cnt"] == 0, "Found NULL customer_ids in table"

    def test_churn_scores_are_in_range(self) -> None:
        """Verify all churn_risk_score values are between 0 and 100."""
        _skip_if_table_missing()
        from python.utils.snowflake_conn import execute_query

        rows = execute_query("""
            SELECT COUNT(*) as cnt
            FROM DBT_DEV_MARTS.FCT_CUSTOMER_CHURN_RISK
            WHERE churn_risk_score < 0 OR churn_risk_score > 100
            """)
        assert rows[0]["cnt"] == 0, "Found churn scores outside 0-100 range"

    def test_export_medium_risk_creates_csv(self, tmp_path) -> None:
        """Run full export against real Snowflake and verify CSV is created."""
        _skip_if_table_missing()
        from python.transformation.export_churn_risk import export_to_csv
        from python.utils.snowflake_conn import execute_query

        rows = execute_query("""
            SELECT * FROM DBT_DEV_MARTS.FCT_CUSTOMER_CHURN_RISK
            WHERE risk_tier = 'Medium Risk'
            ORDER BY churn_risk_score DESC
            LIMIT 10
            """)
        if not rows:
            pytest.skip("No Medium Risk customers found in Snowflake")

        output = str(tmp_path / "test_medium_risk.csv")
        result = export_to_csv(rows, output_path=output)

        assert os.path.exists(result), "CSV file was not created"

        with open(result, newline="") as f:
            reader = csv.DictReader(f)
            exported_rows = list(reader)

        assert len(exported_rows) == len(rows)
        assert "customer_id" in exported_rows[0]
        assert "churn_risk_score" in exported_rows[0]
        assert "risk_tier" in exported_rows[0]
