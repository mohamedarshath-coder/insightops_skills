from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

import snowflake.connector
from snowflake.connector import SnowflakeConnection

from python.utils.config import get, require
from python.utils.logger import get_logger

logger = get_logger(__name__)


def get_connection() -> SnowflakeConnection:
    logger.debug("Opening Snowflake connection")
    return snowflake.connector.connect(
        account=require("SNOWFLAKE_ACCOUNT"),
        user=require("SNOWFLAKE_USER"),
        password=require("SNOWFLAKE_PASSWORD"),
        role=get("SNOWFLAKE_ROLE", "TRANSFORMER"),
        warehouse=get("SNOWFLAKE_WAREHOUSE", "TRANSFORM_WH"),
        database=get("SNOWFLAKE_DATABASE", "ANALYTICS"),
        schema=get("SNOWFLAKE_SCHEMA", "DBT_DEV"),
        session_parameters={
            "QUERY_TAG": get("SNOWFLAKE_QUERY_TAG", "ai-sdlc"),
        },
    )


@contextmanager
def snowflake_cursor() -> Generator:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
        conn.commit()
    finally:
        conn.close()
        logger.debug("Snowflake connection closed")


def execute_query(sql: str, params: tuple = ()) -> list[dict]:
    with snowflake_cursor() as cursor:
        cursor.execute(sql, params)
        columns = [col[0].lower() for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
