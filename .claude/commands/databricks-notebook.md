Create a Databricks PySpark notebook for: $ARGUMENTS

---

## Step 1 — Determine the Notebook Type

Based on $ARGUMENTS, classify the notebook:

| Type | Location | Pattern |
|------|----------|---------|
| Raw data ingestion (source → Delta) | `databricks/notebooks/ingestion/` | Read source, enforce schema, write Delta |
| Data transformation (Delta → Delta) | `databricks/notebooks/transformation/` | PySpark joins/aggs, write Delta |
| Analytics / ML | `databricks/notebooks/analytics/` | Read marts, compute metrics or model |

If uncertain, ask which type before writing code.

---

## Step 2 — Read Existing Notebooks for Patterns

Read at least one existing notebook from the target folder:
```bash
cat databricks/notebooks/ingestion/ingest_orders.py
# or
cat databricks/notebooks/transformation/compute_customer_ltv.py
```

Follow the same structure exactly.

---

## Step 3 — Write the Notebook

Create `databricks/notebooks/<type>/<descriptive_name>.py`

Required structure:
```python
# Databricks notebook source
# MAGIC %md
# MAGIC # <Title>
# MAGIC <One-paragraph description of what this notebook does>

# COMMAND ----------

# All imports at the top
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
import dbutils  # noqa: F401

# COMMAND ----------

# Widget parameters — every configurable value must be a widget
dbutils.widgets.text("input_table",  "default_value", "Input Table")
dbutils.widgets.text("output_table", "default_value", "Output Table")

INPUT_TABLE  = dbutils.widgets.get("input_table")
OUTPUT_TABLE = dbutils.widgets.get("output_table")

# COMMAND ----------

# Main logic — each logical section in its own command cell

# COMMAND ----------

# Final write — always explicit format, mode, and option
(
    result_df.write
    .format("delta")
    .mode("overwrite")            # or "append" for incremental
    .option("mergeSchema", "true")
    .saveAsTable(OUTPUT_TABLE)
)

print(f"Written {result_df.count():,} rows to {OUTPUT_TABLE}")
```

Rules:
- Always `dbutils.widgets` for ALL parameters — no hardcoded paths or table names
- Use `SparkSession.builder.appName("<name>").getOrCreate()` (not `spark` global)
  unless this is a pure notebook (Databricks provides `spark` automatically — use it)
- Schema enforcement via `StructType` for ingestion notebooks
- Add `badRecordsPath` option for ingestion to capture malformed records
- Use `F.current_timestamp()` for audit columns, not Python `datetime`
- For large writes, add `spark.conf.set("spark.sql.shuffle.partitions", "200")`

---

## Step 4 — Update the Job Config (if scheduled)

If this notebook should run on a schedule, add a task to `databricks/jobs/daily_pipeline.yml`:

```yaml
- task_key: <descriptive_task_key>
  depends_on:
    - task_key: <upstream_task_key>   # if it depends on another task
  job_cluster_key: transform_cluster
  notebook_task:
    notebook_path: /Repos/ai-sdlc/databricks/notebooks/<type>/<notebook_name>
    base_parameters:
      input_table: <default_input>
      output_table: <default_output>
```

---

## Step 5 — Document Expected Inputs/Outputs

Add a markdown cell near the top of the notebook:

```python
# MAGIC %md
# MAGIC ## Inputs / Outputs
# MAGIC
# MAGIC | Parameter | Default | Description |
# MAGIC |-----------|---------|-------------|
# MAGIC | input_table | ... | Source Delta table |
# MAGIC | output_table | ... | Target Delta table |
# MAGIC
# MAGIC **Input schema:** `column_name (type)` ...
# MAGIC **Output schema:** `column_name (type)` ...
```

---

## Step 6 — Report

Show the user:
1. The notebook file path
2. All widget parameters and their defaults
3. Whether the job YAML was updated
4. Any Databricks cluster requirements (if the notebook needs special libraries)
