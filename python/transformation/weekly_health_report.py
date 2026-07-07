"""Generate a weekly customer health report from multiple Snowflake mart tables.

Usage:
  python -m python.transformation.weekly_health_report
  python -m python.transformation.weekly_health_report \
      --schema DBT_PROD_MARTS --output output/weekly_health_report.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from python.utils.logger import get_logger
from python.utils.snowflake_conn import execute_query

logger = get_logger(__name__)

CHURN_RISK_QUERY = """
SELECT
    risk_tier,
    COUNT(*) as customer_count
FROM {schema}.FCT_CUSTOMER_CHURN_RISK
GROUP BY risk_tier
"""

LTV_QUERY = """
SELECT
    ROUND(AVG(total_revenue), 2) as avg_lifetime_value
FROM {schema}.FCT_CUSTOMER_LIFETIME_VALUE
"""

RETENTION_QUERY = """
SELECT
    retention_rate_pct
FROM {schema}.FCT_COHORT_RETENTION
ORDER BY cohort_month DESC, period_number DESC
LIMIT 1
"""


def fetch_churn_risk_counts(schema: str = "DBT_DEV_MARTS") -> Dict[str, int]:
    """Fetch customer counts by risk tier from fct_customer_churn_risk.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        Dict with high_risk_count, medium_risk_count, low_risk_count.
    """
    rows = execute_query(CHURN_RISK_QUERY.format(schema=schema))
    counts = {"high_risk_count": 0, "medium_risk_count": 0, "low_risk_count": 0}
    for row in rows:
        tier = row["risk_tier"]
        count = row["customer_count"]
        if tier == "High Risk":
            counts["high_risk_count"] = count
        elif tier == "Medium Risk":
            counts["medium_risk_count"] = count
        elif tier == "Low Risk":
            counts["low_risk_count"] = count
    logger.info(f"Churn risk counts: {counts}")
    return counts


def fetch_avg_lifetime_value(schema: str = "DBT_DEV_MARTS") -> float:
    """Fetch average customer lifetime value from fct_customer_lifetime_value.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        Average lifetime value as float.
    """
    rows = execute_query(LTV_QUERY.format(schema=schema))
    avg_ltv = float(rows[0]["avg_lifetime_value"]) if rows else 0.0
    logger.info(f"Average lifetime value: {avg_ltv}")
    return avg_ltv


def fetch_latest_retention_rate(schema: str = "DBT_DEV_MARTS") -> float:
    """Fetch the latest retention rate from fct_cohort_retention.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        Latest retention rate as float.
    """
    rows = execute_query(RETENTION_QUERY.format(schema=schema))
    retention_rate = float(rows[0]["retention_rate_pct"]) if rows else 0.0
    logger.info(f"Latest retention rate: {retention_rate}%")
    return retention_rate


def build_health_report(schema: str = "DBT_DEV_MARTS") -> Dict:
    """Build the full weekly health report from all 3 mart tables.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        Dict with all health metrics.
    """
    logger.info(f"Building weekly health report from schema: {schema}")

    churn_counts = fetch_churn_risk_counts(schema=schema)
    avg_ltv = fetch_avg_lifetime_value(schema=schema)
    retention_rate = fetch_latest_retention_rate(schema=schema)

    report = {
        "schema": schema,
        "high_risk_count": churn_counts["high_risk_count"],
        "medium_risk_count": churn_counts["medium_risk_count"],
        "low_risk_count": churn_counts["low_risk_count"],
        "avg_lifetime_value": avg_ltv,
        "latest_retention_rate": retention_rate,
    }

    logger.info(f"Health report built: {report}")
    return report


def export_to_json(
    report: Dict,
    output_path: str = "output/weekly_health_report.json",
) -> str:
    """Export the health report to a JSON file.

    Args:
        report: Health report dict from build_health_report.
        output_path: Destination JSON file path.

    Returns:
        Absolute path of the written JSON file.
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    import os

    abs_path = os.path.abspath(output_path)
    logger.info(f"Health report exported to {abs_path}")
    return abs_path


def run_report(
    schema: str = "DBT_DEV_MARTS",
    output_path: str = "output/weekly_health_report.json",
) -> str:
    """Build and export the weekly health report.

    Args:
        schema: Snowflake schema containing the mart tables.
        output_path: Destination JSON file path.

    Returns:
        Absolute path of the written JSON file.
    """
    report = build_health_report(schema=schema)
    return export_to_json(report, output_path=output_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate weekly customer health report"
    )
    parser.add_argument("--schema", default="DBT_DEV_MARTS", help="Snowflake schema")
    parser.add_argument(
        "--output",
        default="output/weekly_health_report.json",
        help="Output JSON path",
    )
    args = parser.parse_args()

    path = run_report(schema=args.schema, output_path=args.output)
    print(f"[OK] Health report exported to: {path}")
