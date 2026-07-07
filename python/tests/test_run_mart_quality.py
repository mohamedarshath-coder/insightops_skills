"""Unit tests for the mart data quality runner."""

from unittest.mock import patch

from python.transformation.data_quality import QualityResult
from python.transformation.run_mart_quality import run_quality_checks


def _pass(check_name: str = "not_null") -> QualityResult:
    return QualityResult(check_name, "table", "col", passed=True)


def _fail(check_name: str = "not_null") -> QualityResult:
    return QualityResult(check_name, "table", "col", passed=False, failed_rows=3)


@patch("python.transformation.run_mart_quality.check_unique")
@patch("python.transformation.run_mart_quality.check_not_null")
def test_run_quality_checks_all_pass(mock_not_null, mock_unique):
    mock_not_null.return_value = _pass("not_null")
    mock_unique.return_value = _pass("unique")
    result = run_quality_checks(schema="TEST_SCHEMA")
    assert result is True


@patch("python.transformation.run_mart_quality.check_unique")
@patch("python.transformation.run_mart_quality.check_not_null")
def test_run_quality_checks_with_failure(mock_not_null, mock_unique):
    mock_not_null.return_value = _fail("not_null")
    mock_unique.return_value = _pass("unique")
    result = run_quality_checks(schema="TEST_SCHEMA")
    assert result is False


@patch("python.transformation.run_mart_quality.check_unique")
@patch("python.transformation.run_mart_quality.check_not_null")
def test_run_quality_checks_uses_schema(mock_not_null, mock_unique):
    mock_not_null.return_value = _pass()
    mock_unique.return_value = _pass()
    run_quality_checks(schema="MY_SCHEMA")
    calls = [str(c) for c in mock_not_null.call_args_list]
    assert any("MY_SCHEMA" in c for c in calls)
