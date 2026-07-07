"""Load a CSV file into a Snowflake table using PUT + COPY INTO."""

from __future__ import annotations

from pathlib import Path

import click

from python.utils.logger import get_logger
from python.utils.snowflake_conn import snowflake_cursor

logger = get_logger(__name__)


@click.command()
@click.option(
    "--file",
    "file_path",
    required=True,
    type=click.Path(exists=True),
    help="Local CSV file path",
)
@click.option("--table", required=True, help="Target Snowflake table (schema.table)")
@click.option(
    "--truncate", is_flag=True, default=False, help="Truncate table before loading"
)
def load_csv(file_path: str, table: str, truncate: bool) -> None:
    path = Path(file_path).resolve()
    stage_name = f"@%{table.split('.')[-1]}"

    with snowflake_cursor() as cursor:
        if truncate:
            logger.info(f"Truncating {table}")
            cursor.execute(f"TRUNCATE TABLE {table}")

        logger.info(f"Uploading {path.name} to stage")
        cursor.execute(
            f"PUT file://{path} {stage_name} OVERWRITE = TRUE AUTO_COMPRESS = TRUE"
        )

        logger.info(f"Copying into {table}")
        result = cursor.execute(f"""
            COPY INTO {table}
            FROM {stage_name}/{path.name}.gz
            FILE_FORMAT = (
                TYPE = CSV
                SKIP_HEADER = 1
                FIELD_OPTIONALLY_ENCLOSED_BY = '"'
                EMPTY_FIELD_AS_NULL = TRUE
                NULL_IF = ('NULL', 'null', '')
                ERROR_ON_COLUMN_COUNT_MISMATCH = FALSE
            )
            PURGE = FALSE
            FORCE = TRUE
            ON_ERROR = ABORT_STATEMENT
            """).fetchone()

        rows_loaded = result[3] if result else 0
        logger.info(f"Loaded {rows_loaded:,} rows into {table}")


if __name__ == "__main__":
    load_csv()
