Create a new DBT model based on this requirement: $ARGUMENTS

Follow these steps precisely. Every DBT model requires **3 files** (the triplet): `.sql` + `.yml` + `.md`.

---

## Step 1 — Determine the Layer

Based on the requirement, decide which layer this belongs to:

| Requirement type | Layer | Prefix | Location |
|-----------------|-------|--------|----------|
| Clean a raw source table | Staging | `stg_` | `dbt/models/staging/` |
| Join or aggregate intermediate business logic | Intermediate | `int_` | `dbt/models/intermediate/` |
| Final fact table (events, transactions) | Mart | `fct_` | `dbt/models/marts/` |
| Final dimension table (customers, products) | Mart | `dim_` | `dbt/models/marts/` |

If the layer is ambiguous, ask before continuing.

---

## Step 2 — Find Upstream Dependencies

Search for models or sources this new model will depend on:
```bash
ls dbt/models/staging/
cat dbt/models/sources.yml
grep -r "<relevant_column>" dbt/models/
```

Read the upstream models fully before writing SQL.

---

## Step 3 — Write the SQL Model

Create `dbt/models/<layer>/<model_name>.sql` following this structure:

```sql
-- For staging models:
with source as (
    select * from {{ source('<source_name>', '<table_name>') }}
),
renamed as (
    select
        <column> as <clean_name>,
        ...
    from source
)
select * from renamed

-- For intermediate/mart models:
with <upstream_model> as (
    select * from {{ ref('<upstream_model_name>') }}
),
...
select
    ...,
    current_timestamp() as dbt_updated_at
from ...
```

Rules:
- Use `{{ source() }}` only in staging; use `{{ ref() }}` everywhere else
- For fact tables: add `{{ config(materialized='incremental', unique_key='...', incremental_strategy='merge') }}`
- Cast timestamps to `timestamp_ntz`
- Always add `current_timestamp() as dbt_updated_at` as the last column
- No hardcoded thresholds — use `{{ var('threshold_name', default_value) }}`

---

## Step 4 — Write the Schema YAML

Create or update `dbt/models/<layer>/<layer>.yml` to add the new model:

```yaml
- name: <model_name>
  description: <one-sentence description of what this model represents>
  columns:
    - name: <pk_column>
      description: Primary key.
      data_tests: [unique, not_null]
    - name: <fk_column>
      description: Foreign key to <upstream_model>.
      data_tests: [not_null]
    - name: <status_column>
      description: <what it represents>
      data_tests:
        - accepted_values:
            values: [...]
    - name: dbt_updated_at
      description: Timestamp when this row was last refreshed by dbt.
    - name: email                          # example — any PII column
      description: Customer email address.
      meta:
        pii: true
      data_tests: [not_null]
```

Every model MUST have:
- `description` at model level
- `unique` + `not_null` on the primary key
- `not_null` on all foreign keys
- `meta: {pii: true}` on any column containing personal data (email, name, phone, address, SSN, IP address, device ID)

---

## Step 5 — Write the Model Documentation File

Create `dbt/models/<layer>/<model_name>.md`.

This is the **third required file** in the triplet. Use this exact structure:

```markdown
# <model_name>

## Overview

<2-3 sentence description of what this model does, what business question it answers, and who uses it.>

## Grain

One row per <describe the grain — e.g., "customer per cohort month", "product per week">.

## Sources

| Upstream Model | Why |
|---|---|
| `<ref_model_1>` | <what data it provides> |
| `<ref_model_2>` | <what data it provides> |

## Key Columns

| Column | Description |
|---|---|
| `<pk_column>` | Primary key. |
| `<important_col>` | <business meaning> |
| `dbt_updated_at` | Row freshness timestamp. |

## Business Logic Notes

- <Any non-obvious calculation or threshold — e.g., "Churn score above 70 = High Risk">
- <Any known data quality caveat or limitation>

## Development History

| Date       | Author              | Ticket       | Description                  |
|------------|---------------------|--------------|------------------------------|
| <YYYY-MM-DD> | <name from git config> | $ARGUMENTS | Initial model creation     |
```

**Important:** Every future change to this model must append a new row to the Development History table.

---

## Step 6 — Verify Model Compiles

```bash
cd dbt && dbt compile --select <model_name> --profiles-dir ~/.dbt
```

Review the compiled SQL in `dbt/target/compiled/` to confirm it looks correct before running.

---

## Step 7 — Run and Test, Capture Output

Create the output directory and run with output capture:
```bash
mkdir -p tmp/dbt-output/<model_name>

cd dbt && dbt run --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/<model_name>/dbt_run.txt

cd dbt && dbt test --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/<model_name>/dbt_test.txt
```

If any test fails:
1. Show the failing test name and the compiled SQL from `dbt/target/compiled/`
2. Explain why it failed (duplicate keys, null values, type mismatch)
3. Propose a specific fix
4. **Ask the user to confirm the fix before re-running**

Fix common issues:
- Unique key violation → add `distinct` or a dedup CTE with `row_number()`
- Not null failure → add `coalesce()` or filter with explanation
- Type error → add explicit `cast()`

---

## Step 8 — Check Lineage

Trace the full lineage of the new model:
- What raw sources does it ultimately depend on?
- What downstream models might reference it? Run: `grep -r "<model_name>" dbt/models/`

---

## Step 9 — Report

Show the user:
1. All 3 file paths created (`.sql`, `.yml`, `.md`)
2. Summary of what the model does and its grain
3. Row count from the dbt run
4. All tests that passed
5. Location of captured output: `tmp/dbt-output/<model_name>/`
6. Any assumptions made that should be validated by the business

