"""Export High Risk churn customers from Snowflake to CSV.

Usage:
  python -m python.transformation.export_churn_risk
  python -m python.transformation.export_churn_risk \
      --schema DBT_PROD_MARTS --output output/churn_risk_high_risk.csv
"""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import List

from python.utils.logger import get_logger
from python.utils.snowflake_conn import execute_query

logger = get_logger(__name__)

QUERY = """
SELECT
    customer_id,
    last_order_date,
    total_orders,
    recency_days,
    avg_days_between_orders,
    recency_gap_ratio,
    frequency_trend,
    spend_trend,
    churn_risk_score,
    risk_tier
FROM {schema}.FCT_CUSTOMER_CHURN_RISK
WHERE risk_tier = 'High Risk'
ORDER BY churn_risk_score DESC
"""


def fetch_high_risk_customers(schema: str = "DBT_DEV_MARTS") -> List[dict]:
    """Fetch all High Risk customers from fct_customer_churn_risk.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        List of dicts, one per High Risk customer.
    """
    sql = QUERY.format(schema=schema)
    logger.info(f"Querying High Risk customers from {schema}.FCT_CUSTOMER_CHURN_RISK")
    rows = execute_query(sql)
    logger.info(f"Found {len(rows)} High Risk customers")
    return rows


def export_to_csv(
    rows: List[dict],
    output_path: str = "output/churn_risk_high_risk.csv",
) -> str:
    """Write rows to a CSV file.

    Args:
        rows: List of dicts from fetch_high_risk_customers.
        output_path: Path to write the CSV file.

    Returns:
        Absolute path of the written file.
    """
    if not rows:
        logger.warning("No High Risk customers found — CSV not created")
        return ""

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    abs_path = os.path.abspath(output_path)
    logger.info(f"Exported {len(rows)} rows to {abs_path}")
    return abs_path


def run_export(
    schema: str = "DBT_DEV_MARTS",
    output_path: str = "output/churn_risk_high_risk.csv",
) -> str:
    """Fetch High Risk customers and export to CSV.

    Args:
        schema: Snowflake schema containing the mart tables.
        output_path: Destination CSV file path.

    Returns:
        Absolute path of the written CSV file, or empty string if no rows.
    """
    rows = fetch_high_risk_customers(schema=schema)
    return export_to_csv(rows, output_path=output_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Export High Risk churn customers to CSV"
    )
    parser.add_argument("--schema", default="DBT_DEV_MARTS", help="Snowflake schema")
    parser.add_argument(
        "--output",
        default="output/churn_risk_high_risk.csv",
        help="Output CSV path",
    )
    args = parser.parse_args()

    path = run_export(schema=args.schema, output_path=args.output)
    if path:
        print(f"[OK] CSV exported to: {path}")
    else:
        print("[WARN] No High Risk customers found — no file created")
