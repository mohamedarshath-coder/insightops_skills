# Databricks notebook source
# MAGIC %md
# MAGIC # Ingest Orders
# MAGIC Reads orders from source API/S3, applies schema enforcement, and writes to the RAW Delta table.

# COMMAND ----------

import dbutils  # noqa: F401 - provided by Databricks runtime
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField,
    StringType, DoubleType, TimestampType
)

# COMMAND ----------

dbutils.widgets.text("source_path", "s3://data-lake/raw/orders/", "Source Path")
dbutils.widgets.text("target_table", "raw.ecommerce.orders", "Target Table")
dbutils.widgets.text("load_mode", "append", "Load Mode (append/overwrite)")

SOURCE_PATH  = dbutils.widgets.get("source_path")
TARGET_TABLE = dbutils.widgets.get("target_table")
LOAD_MODE    = dbutils.widgets.get("load_mode")

# COMMAND ----------

ORDER_SCHEMA = StructType([
    StructField("order_id",        StringType(),    nullable=False),
    StructField("customer_id",     StringType(),    nullable=False),
    StructField("status",          StringType(),    nullable=True),
    StructField("total_amount",    DoubleType(),    nullable=True),
    StructField("discount_amount", DoubleType(),    nullable=True),
    StructField("created_at",      TimestampType(), nullable=False),
    StructField("updated_at",      TimestampType(), nullable=True),
])

# COMMAND ----------

spark = SparkSession.builder.appName("IngestOrders").getOrCreate()

df = (
    spark.read
    .schema(ORDER_SCHEMA)
    .option("header", "true")
    .option("badRecordsPath", SOURCE_PATH + "_bad_records/")
    .csv(SOURCE_PATH)
)

df_with_metadata = df.withColumn("_loaded_at", F.current_timestamp())

(
    df_with_metadata.write
    .format("delta")
    .mode(LOAD_MODE)
    .option("mergeSchema", "true")
    .saveAsTable(TARGET_TABLE)
)

count = df_with_metadata.count()
print(f"Loaded {count:,} rows into {TARGET_TABLE}")
