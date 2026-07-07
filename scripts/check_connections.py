"""Verify connectivity to Snowflake and Databricks before running pipelines."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import load_config  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def check_snowflake() -> bool:
    try:
        import snowflake.connector

        from python.utils.config import require

        conn = snowflake.connector.connect(
            account=require("SNOWFLAKE_ACCOUNT"),
            user=require("SNOWFLAKE_USER"),
            password=require("SNOWFLAKE_PASSWORD"),
        )
        cursor = conn.cursor()
        cursor.execute("SELECT CURRENT_VERSION()")
        version = cursor.fetchone()[0]
        conn.close()
        logger.info(f"[PASS] Snowflake connected — version {version}")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Snowflake connection failed: {e}")
        return False


def check_databricks() -> bool:
    try:
        from databricks.sdk import WorkspaceClient

        from python.utils.config import require

        client = WorkspaceClient(
            host=require("DATABRICKS_HOST"),
            token=require("DATABRICKS_TOKEN"),
        )
        me = client.current_user.me()
        logger.info(f"[PASS] Databricks connected — user: {me.user_name}")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Databricks connection failed: {e}")
        return False


def check_jira() -> bool:
    try:
        import requests
        from requests.auth import HTTPBasicAuth

        from python.utils.config import require

        resp = requests.get(
            f"{require('JIRA_BASE_URL')}/rest/api/3/myself",
            auth=HTTPBasicAuth(require("JIRA_EMAIL"), require("JIRA_API_TOKEN")),
        )
        resp.raise_for_status()
        logger.info(f"[PASS] Jira connected — user: {resp.json().get('displayName')}")
        return True
    except Exception as e:
        logger.error(f"[FAIL] Jira connection failed: {e}")
        return False


if __name__ == "__main__":
    load_config()
    results = {
        "Snowflake": check_snowflake(),
        "Databricks": check_databricks(),
        "Jira": check_jira(),
    }
    failed = [k for k, v in results.items() if not v]
    if failed:
        logger.error(f"Failed connections: {', '.join(failed)}")
        sys.exit(1)
    logger.info("All connections OK")
