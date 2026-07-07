"""Unit tests for export_churn_risk.py — Snowflake connection is mocked."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from python.transformation.export_churn_risk import (
    export_to_csv,
    fetch_high_risk_customers,
    run_export,
)

MOCK_ROWS = [
    {
        "customer_id": "C001",
        "last_order_date": "2024-01-15",
        "total_orders": 5,
        "recency_days": 120,
        "avg_days_between_orders": 30.0,
        "recency_gap_ratio": 4.0,
        "frequency_trend": 0.5,
        "spend_trend": 0.6,
        "churn_risk_score": 85.0,
        "risk_tier": "High Risk",
    },
    {
        "customer_id": "C002",
        "last_order_date": "2024-01-10",
        "total_orders": 3,
        "recency_days": 150,
        "avg_days_between_orders": 45.0,
        "recency_gap_ratio": 3.3,
        "frequency_trend": 0.4,
        "spend_trend": 0.5,
        "churn_risk_score": 78.0,
        "risk_tier": "High Risk",
    },
]


class TestFetchHighRiskCustomers:
    @patch("python.transformation.export_churn_risk.execute_query")
    def test_returns_rows(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_ROWS
        result = fetch_high_risk_customers(schema="DBT_DEV_MARTS")
        assert len(result) == 2
        assert result[0]["risk_tier"] == "High Risk"

    @patch("python.transformation.export_churn_risk.execute_query")
    def test_uses_correct_schema(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = []
        fetch_high_risk_customers(schema="DBT_PROD_MARTS")
        called_sql = mock_execute.call_args[0][0]
        assert "DBT_PROD_MARTS" in called_sql

    @patch("python.transformation.export_churn_risk.execute_query")
    def test_filters_high_risk_only(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_ROWS
        fetch_high_risk_customers()
        called_sql = mock_execute.call_args[0][0]
        assert "High Risk" in called_sql


class TestExportToCsv:
    def test_creates_csv_file(self, tmp_path: pytest.TempPathFactory) -> None:
        output = str(tmp_path / "test_output.csv")
        result = export_to_csv(MOCK_ROWS, output_path=output)
        assert os.path.exists(result)

    def test_csv_has_correct_columns(self, tmp_path: pytest.TempPathFactory) -> None:
        import csv

        output = str(tmp_path / "test_output.csv")
        export_to_csv(MOCK_ROWS, output_path=output)
        with open(output, newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
        assert "customer_id" in headers
        assert "churn_risk_score" in headers
        assert "risk_tier" in headers

    def test_csv_row_count(self, tmp_path: pytest.TempPathFactory) -> None:
        import csv

        output = str(tmp_path / "test_output.csv")
        export_to_csv(MOCK_ROWS, output_path=output)
        with open(output, newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 2

    def test_empty_rows_returns_empty_string(self) -> None:
        result = export_to_csv([], output_path="output/test.csv")
        assert result == ""


class TestRunExport:
    @patch("python.transformation.export_churn_risk.execute_query")
    def test_full_pipeline(
        self, mock_execute: MagicMock, tmp_path: pytest.TempPathFactory
    ) -> None:
        mock_execute.return_value = MOCK_ROWS
        output = str(tmp_path / "churn_risk_high_risk.csv")
        result = run_export(schema="DBT_DEV_MARTS", output_path=output)
        assert os.path.exists(result)
        assert result.endswith(".csv")

    @patch("python.transformation.export_churn_risk.execute_query")
    def test_no_rows_returns_empty(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = []
        result = run_export()
        assert result == ""
