"""Data quality checks — run before promoting data between layers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from python.utils.logger import get_logger
from python.utils.snowflake_conn import execute_query

logger = get_logger(__name__)


@dataclass
class QualityResult:
    check_name: str
    table: str
    column: Optional[str]
    passed: bool
    failed_rows: int = 0
    message: str = ""


def check_not_null(table: str, column: str) -> QualityResult:
    rows = execute_query(f"SELECT COUNT(*) AS cnt FROM {table} WHERE {column} IS NULL")
    failed = rows[0]["cnt"]
    return QualityResult(
        check_name="not_null",
        table=table,
        column=column,
        passed=failed == 0,
        failed_rows=failed,
        message=f"{failed} null values found" if failed else "OK",
    )


def check_unique(table: str, column: str) -> QualityResult:
    rows = execute_query(
        f"SELECT COUNT(*) - COUNT(DISTINCT {column}) AS dupes FROM {table}"
    )
    dupes = rows[0]["dupes"]
    return QualityResult(
        check_name="unique",
        table=table,
        column=column,
        passed=dupes == 0,
        failed_rows=dupes,
        message=f"{dupes} duplicate values found" if dupes else "OK",
    )


def check_freshness(
    table: str, timestamp_col: str, max_hours: int = 24
) -> QualityResult:
    rows = execute_query(f"""
        SELECT DATEDIFF('hour', MAX({timestamp_col}), CURRENT_TIMESTAMP()) AS hours_stale
        FROM {table}
        """)
    hours_stale = rows[0]["hours_stale"] or 0
    passed = hours_stale <= max_hours
    return QualityResult(
        check_name="freshness",
        table=table,
        column=timestamp_col,
        passed=passed,
        message=f"Data is {hours_stale}h stale (threshold: {max_hours}h)",
    )


def run_suite(checks: list[QualityResult]) -> bool:
    all_passed = True
    for check in checks:
        status = "PASS" if check.passed else "FAIL"
        logger.info(
            f"[{status}] {check.check_name} on {check.table}.{check.column}: {check.message}"
        )
        if not check.passed:
            all_passed = False
    return all_passed
