"""Nightly data quality checks — runs against staging or prod.

Used by the nightly_tests.yml workflow.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from python.transformation.data_quality import (  # noqa: E402
    check_freshness,
    check_not_null,
    check_unique,
    run_suite,
)
from python.utils.config import get  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def build_suite(db: str, schema: str) -> list:
    prefix = f"{db}.{schema}"
    return [
        check_not_null(f"{prefix}.FCT_ORDERS", "order_id"),
        check_not_null(f"{prefix}.FCT_ORDERS", "customer_id"),
        check_unique(f"{prefix}.FCT_ORDERS", "order_id"),
        check_not_null(f"{prefix}.DIM_CUSTOMERS", "customer_id"),
        check_unique(f"{prefix}.DIM_CUSTOMERS", "customer_id"),
        check_unique(f"{prefix}.DIM_CUSTOMERS", "email"),
        check_not_null(f"{prefix}.DIM_PRODUCTS", "product_id"),
        check_unique(f"{prefix}.DIM_PRODUCTS", "product_id"),
        check_freshness(f"{prefix}.FCT_ORDERS", "dbt_updated_at", max_hours=25),
        check_freshness(f"{prefix}.DIM_CUSTOMERS", "dbt_updated_at", max_hours=25),
    ]


if __name__ == "__main__":
    db = get("SNOWFLAKE_DATABASE", "ANALYTICS")
    # Schema comes from env — nightly_tests.yml sets SNOWFLAKE_NIGHTLY_SCHEMA
    schema = get("SNOWFLAKE_NIGHTLY_SCHEMA", "DBT_PROD_MARTS")
    logger.info(f"Running nightly quality checks on {db}.{schema}...")
    suite = build_suite(db, schema)
    passed = run_suite(suite)
    if not passed:
        logger.error("Nightly quality checks FAILED")
        sys.exit(1)
    logger.info("Nightly quality checks PASSED")
