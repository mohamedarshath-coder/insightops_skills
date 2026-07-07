"""Unit tests for weekly_health_report.py — all Snowflake calls are mocked."""

from __future__ import annotations

import json
import os
from unittest.mock import MagicMock, patch

import pytest

from python.transformation.weekly_health_report import (
    build_health_report,
    export_to_json,
    fetch_avg_lifetime_value,
    fetch_churn_risk_counts,
    fetch_latest_retention_rate,
    run_report,
)

MOCK_CHURN_ROWS = [
    {"risk_tier": "High Risk", "customer_count": 50},
    {"risk_tier": "Medium Risk", "customer_count": 200},
    {"risk_tier": "Low Risk", "customer_count": 750},
]

MOCK_LTV_ROWS = [{"avg_lifetime_value": 342.50}]

MOCK_RETENTION_ROWS = [{"retention_rate_pct": 68.5}]


class TestFetchChurnRiskCounts:
    @patch("python.transformation.weekly_health_report.execute_query")
    def test_returns_correct_counts(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_CHURN_ROWS
        result = fetch_churn_risk_counts()
        assert result["high_risk_count"] == 50
        assert result["medium_risk_count"] == 200
        assert result["low_risk_count"] == 750

    @patch("python.transformation.weekly_health_report.execute_query")
    def test_uses_correct_schema(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_CHURN_ROWS
        fetch_churn_risk_counts(schema="DBT_PROD_MARTS")
        called_sql = mock_execute.call_args[0][0]
        assert "DBT_PROD_MARTS" in called_sql

    @patch("python.transformation.weekly_health_report.execute_query")
    def test_empty_rows_returns_zeros(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = []
        result = fetch_churn_risk_counts()
        assert result["high_risk_count"] == 0
        assert result["medium_risk_count"] == 0
        assert result["low_risk_count"] == 0


class TestFetchAvgLifetimeValue:
    @patch("python.transformation.weekly_health_report.execute_query")
    def test_returns_correct_value(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_LTV_ROWS
        result = fetch_avg_lifetime_value()
        assert result == 342.50

    @patch("python.transformation.weekly_health_report.execute_query")
    def test_empty_rows_returns_zero(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = []
        result = fetch_avg_lifetime_value()
        assert result == 0.0


class TestFetchLatestRetentionRate:
    @patch("python.transformation.weekly_health_report.execute_query")
    def test_returns_correct_rate(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = MOCK_RETENTION_ROWS
        result = fetch_latest_retention_rate()
        assert result == 68.5

    @patch("python.transformation.weekly_health_report.execute_query")
    def test_empty_rows_returns_zero(self, mock_execute: MagicMock) -> None:
        mock_execute.return_value = []
        result = fetch_latest_retention_rate()
        assert result == 0.0


class TestExportToJson:
    def test_creates_json_file(self, tmp_path: pytest.TempPathFactory) -> None:
        report = {"high_risk_count": 50, "avg_lifetime_value": 342.50}
        output = str(tmp_path / "test_report.json")
        result = export_to_json(report, output_path=output)
        assert os.path.exists(result)

    def test_json_has_correct_fields(self, tmp_path: pytest.TempPathFactory) -> None:
        report = {
            "high_risk_count": 50,
            "medium_risk_count": 200,
            "low_risk_count": 750,
            "avg_lifetime_value": 342.50,
            "latest_retention_rate": 68.5,
        }
        output = str(tmp_path / "test_report.json")
        export_to_json(report, output_path=output)
        with open(output, encoding="utf-8") as f:
            loaded = json.load(f)
        assert loaded["high_risk_count"] == 50
        assert loaded["avg_lifetime_value"] == 342.50
        assert loaded["latest_retention_rate"] == 68.5


class TestBuildHealthReport:
    @patch("python.transformation.weekly_health_report.execute_query")
    def test_returns_all_fields(self, mock_execute: MagicMock) -> None:
        mock_execute.side_effect = [
            MOCK_CHURN_ROWS,
            MOCK_LTV_ROWS,
            MOCK_RETENTION_ROWS,
        ]
        result = build_health_report()
        assert "high_risk_count" in result
        assert "medium_risk_count" in result
        assert "low_risk_count" in result
        assert "avg_lifetime_value" in result
        assert "latest_retention_rate" in result

    @patch("python.transformation.weekly_health_report.execute_query")
    def test_correct_values(self, mock_execute: MagicMock) -> None:
        mock_execute.side_effect = [
            MOCK_CHURN_ROWS,
            MOCK_LTV_ROWS,
            MOCK_RETENTION_ROWS,
        ]
        result = build_health_report()
        assert result["high_risk_count"] == 50
        assert result["avg_lifetime_value"] == 342.50
        assert result["latest_retention_rate"] == 68.5


class TestRunReport:
    @patch("python.transformation.weekly_health_report.execute_query")
    def test_creates_json_file(
        self, mock_execute: MagicMock, tmp_path: pytest.TempPathFactory
    ) -> None:
        mock_execute.side_effect = [
            MOCK_CHURN_ROWS,
            MOCK_LTV_ROWS,
            MOCK_RETENTION_ROWS,
        ]
        output = str(tmp_path / "weekly_health_report.json")
        result = run_report(output_path=output)
        assert os.path.exists(result)
        assert result.endswith(".json")
