"""Unit tests for data quality checks."""

from unittest.mock import patch

from python.transformation.data_quality import (
    check_freshness,
    check_not_null,
    check_unique,
    run_suite,
)


@patch("python.transformation.data_quality.execute_query")
def test_check_not_null_passes(mock_query):
    mock_query.return_value = [{"cnt": 0}]
    result = check_not_null("orders", "order_id")
    assert result.passed is True
    assert result.failed_rows == 0


@patch("python.transformation.data_quality.execute_query")
def test_check_not_null_fails(mock_query):
    mock_query.return_value = [{"cnt": 5}]
    result = check_not_null("orders", "order_id")
    assert result.passed is False
    assert result.failed_rows == 5


@patch("python.transformation.data_quality.execute_query")
def test_check_unique_passes(mock_query):
    mock_query.return_value = [{"dupes": 0}]
    result = check_unique("customers", "email")
    assert result.passed is True


@patch("python.transformation.data_quality.execute_query")
def test_check_unique_fails(mock_query):
    mock_query.return_value = [{"dupes": 3}]
    result = check_unique("customers", "email")
    assert result.passed is False
    assert result.failed_rows == 3


@patch("python.transformation.data_quality.execute_query")
def test_check_freshness_passes(mock_query):
    mock_query.return_value = [{"hours_stale": 6}]
    result = check_freshness("orders", "_loaded_at", max_hours=24)
    assert result.passed is True


@patch("python.transformation.data_quality.execute_query")
def test_check_freshness_fails(mock_query):
    mock_query.return_value = [{"hours_stale": 36}]
    result = check_freshness("orders", "_loaded_at", max_hours=24)
    assert result.passed is False


def test_run_suite_all_pass():
    from python.transformation.data_quality import QualityResult

    checks = [
        QualityResult("not_null", "t", "c", passed=True),
        QualityResult("unique", "t", "c", passed=True),
    ]
    assert run_suite(checks) is True


def test_run_suite_with_failure():
    from python.transformation.data_quality import QualityResult

    checks = [
        QualityResult("not_null", "t", "c", passed=True),
        QualityResult("unique", "t", "c", passed=False, failed_rows=2),
    ]
    assert run_suite(checks) is False
