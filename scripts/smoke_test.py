"""Post-deploy smoke tests — verify key tables exist and have recent data.

Usage:
  python scripts/smoke_test.py --env staging
  python scripts/smoke_test.py --env prod
"""

from __future__ import annotations

import sys
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parents[1]))
from python.utils.logger import get_logger  # noqa: E402
from python.utils.snowflake_conn import execute_query  # noqa: E402

logger = get_logger(__name__)

# dbt schema pattern: DBT_{TARGET_UPPER}_MARTS (from generate_schema_name macro)
MARTS_SCHEMA = {
    "staging": "ANALYTICS.DBT_STAGING_MARTS",
    "prod": "ANALYTICS.DBT_PROD_MARTS",
}


def build_checks(schema: str) -> list[dict]:
    return [
        {
            "name": "fct_orders has rows",
            "sql": f"SELECT COUNT(*) AS cnt FROM {schema}.FCT_ORDERS",
            "assert": lambda r: r[0]["cnt"] > 0,
            "message": "fct_orders is empty",
        },
        {
            "name": "dim_customers has rows",
            "sql": f"SELECT COUNT(*) AS cnt FROM {schema}.DIM_CUSTOMERS",
            "assert": lambda r: r[0]["cnt"] > 0,
            "message": "dim_customers is empty",
        },
        {
            "name": "fct_orders freshness (< 48h)",
            "sql": (
                f"SELECT DATEDIFF('hour', MAX(dbt_updated_at), CURRENT_TIMESTAMP()) AS hours"
                f" FROM {schema}.FCT_ORDERS"
            ),
            "assert": lambda r: r[0]["hours"] is not None and r[0]["hours"] < 48,
            "message": "fct_orders data is stale (> 48 hours old)",
        },
        {
            "name": "No null order_ids in fct_orders",
            "sql": f"SELECT COUNT(*) AS cnt FROM {schema}.FCT_ORDERS WHERE order_id IS NULL",
            "assert": lambda r: r[0]["cnt"] == 0,
            "message": "Null order_ids found in fct_orders",
        },
        {
            "name": "Customer segments populated",
            "sql": f"SELECT COUNT(DISTINCT customer_segment) AS cnt FROM {schema}.DIM_CUSTOMERS",
            "assert": lambda r: r[0]["cnt"] >= 3,
            "message": "Customer segments look incomplete (< 3 distinct values)",
        },
    ]


@click.command()
@click.option("--env", type=click.Choice(["staging", "prod"]), default="staging")
@click.option("--fail-fast", is_flag=True, help="Stop on first failure")
def main(env: str, fail_fast: bool):
    schema = MARTS_SCHEMA[env]
    logger.info(f"Running smoke tests against {env.upper()} ({schema})")
    checks = build_checks(schema)
    failures = []

    for check in checks:
        try:
            rows = execute_query(check["sql"])
            passed = check["assert"](rows)
        except Exception as e:
            passed = False
            check["message"] = f"Query error: {e}"

        status = "PASS" if passed else "FAIL"
        logger.info(f"  [{status}] {check['name']}")
        if not passed:
            logger.error(f"         -> {check['message']}")
            failures.append(check["name"])
            if fail_fast:
                break

    if failures:
        logger.error(f"FAILED: {len(failures)} smoke test(s) failed: {failures}")
        sys.exit(1)

    logger.info(f"All {len(checks)} smoke tests passed ({env.upper()})")


if __name__ == "__main__":
    main()
