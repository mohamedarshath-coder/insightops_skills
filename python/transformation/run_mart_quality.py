"""Runs data quality checks across all Snowflake mart tables and reports pass/fail."""

import sys

from python.transformation.data_quality import check_not_null, check_unique, run_suite
from python.utils.config import get
from python.utils.logger import get_logger

logger = get_logger(__name__)


def run_quality_checks(schema: str = "") -> bool:
    if not schema:
        schema = get("SNOWFLAKE_MARTS_SCHEMA", "DBT_DEV_MARTS")
    """Run not_null and unique checks on all mart table primary keys.

    Args:
        schema: Snowflake schema containing the mart tables.

    Returns:
        True if all checks pass, False if any fail.
    """
    checks = [
        # fct_orders
        check_not_null(f"{schema}.FCT_ORDERS", "order_id"),
        check_unique(f"{schema}.FCT_ORDERS", "order_id"),
        # dim_customers
        check_not_null(f"{schema}.DIM_CUSTOMERS", "customer_id"),
        check_unique(f"{schema}.DIM_CUSTOMERS", "customer_id"),
        check_unique(f"{schema}.DIM_CUSTOMERS", "email"),
        # fct_customer_lifetime_value
        check_not_null(f"{schema}.FCT_CUSTOMER_LIFETIME_VALUE", "customer_id"),
        check_unique(f"{schema}.FCT_CUSTOMER_LIFETIME_VALUE", "customer_id"),
        # fct_product_return_rate
        check_not_null(f"{schema}.FCT_PRODUCT_RETURN_RATE", "product_id"),
        check_unique(f"{schema}.FCT_PRODUCT_RETURN_RATE", "product_id"),
        # fct_daily_sales
        check_not_null(f"{schema}.FCT_DAILY_SALES", "order_date"),
        check_unique(f"{schema}.FCT_DAILY_SALES", "order_date"),
        # fct_cohort_retention
        check_not_null(f"{schema}.FCT_COHORT_RETENTION", "cohort_month"),
        check_not_null(f"{schema}.FCT_COHORT_RETENTION", "period_number"),
        # fct_revenue_by_region
        check_not_null(f"{schema}.FCT_REVENUE_BY_REGION", "region"),
        check_unique(f"{schema}.FCT_REVENUE_BY_REGION", "region"),
        # fct_category_performance
        check_not_null(f"{schema}.FCT_CATEGORY_PERFORMANCE", "category"),
        check_unique(f"{schema}.FCT_CATEGORY_PERFORMANCE", "category"),
        # fct_weekly_revenue
        check_not_null(f"{schema}.FCT_WEEKLY_REVENUE", "week_start_date"),
        check_unique(f"{schema}.FCT_WEEKLY_REVENUE", "week_start_date"),
        # dim_products
        check_not_null(f"{schema}.DIM_PRODUCTS", "product_id"),
        check_unique(f"{schema}.DIM_PRODUCTS", "product_id"),
        # dim_date
        check_not_null(f"{schema}.DIM_DATE", "date_day"),
        check_unique(f"{schema}.DIM_DATE", "date_day"),
    ]
    return run_suite(checks)


if __name__ == "__main__":
    schema = get("SNOWFLAKE_MARTS_SCHEMA", "DBT_DEV_MARTS")
    logger.info(f"Running data quality checks on schema: {schema}...")
    passed = run_quality_checks(schema)
    if passed:
        logger.info("All mart quality checks passed.")
        sys.exit(0)
    else:
        logger.error("One or more mart quality checks failed.")
        sys.exit(1)
