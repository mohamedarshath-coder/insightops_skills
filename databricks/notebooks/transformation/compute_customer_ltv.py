# Databricks notebook source
# MAGIC %md
# MAGIC # Customer LTV Computation
# MAGIC Computes customer lifetime value using BG/NBD model approximation.
# MAGIC Writes results to `ANALYTICS.MARTS.CUSTOMER_LTV`.

# COMMAND ----------

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import Window
import dbutils  # noqa: F401

# COMMAND ----------

dbutils.widgets.text("orders_table",  "analytics.marts.fct_orders",    "Orders table")
dbutils.widgets.text("output_table",  "analytics.marts.customer_ltv",  "Output table")
dbutils.widgets.text("prediction_days", "365",                          "Prediction horizon (days)")

ORDERS_TABLE    = dbutils.widgets.get("orders_table")
OUTPUT_TABLE    = dbutils.widgets.get("output_table")
PREDICTION_DAYS = int(dbutils.widgets.get("prediction_days"))

# COMMAND ----------

spark = SparkSession.builder.appName("CustomerLTV").getOrCreate()

orders = spark.table(ORDERS_TABLE).filter(
    F.col("status").isin("confirmed", "shipped", "delivered")
)

# ── RFM features ──────────────────────────────────────────────────────────────
snapshot_date = orders.agg(F.max("order_date")).collect()[0][0]

rfm = orders.groupBy("customer_id").agg(
    F.datediff(F.lit(snapshot_date), F.max("order_date")).alias("recency_days"),
    F.count("order_id").alias("frequency"),
    F.sum("net_amount").alias("monetary_total"),
    F.avg("net_amount").alias("monetary_avg"),
    F.min("order_date").alias("first_order_date"),
    F.max("order_date").alias("last_order_date"),
)

# ── Simple LTV score (normalised RFM) ─────────────────────────────────────────
rfm_with_score = rfm.withColumn(
    "recency_score",   F.percent_rank().over(Window.orderBy(F.col("recency_days").asc())),
).withColumn(
    "frequency_score", F.percent_rank().over(Window.orderBy("frequency")),
).withColumn(
    "monetary_score",  F.percent_rank().over(Window.orderBy("monetary_total")),
).withColumn(
    "ltv_score",
    (F.col("recency_score") * 0.3 + F.col("frequency_score") * 0.4 + F.col("monetary_score") * 0.3)
).withColumn(
    "predicted_ltv",
    F.col("monetary_avg") * F.col("frequency_score") * (PREDICTION_DAYS / 365.0)
).withColumn("computed_at", F.current_timestamp())

# COMMAND ----------

(
    rfm_with_score.write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable(OUTPUT_TABLE)
)

print(f"Written {rfm_with_score.count():,} customer LTV records to {OUTPUT_TABLE}")
