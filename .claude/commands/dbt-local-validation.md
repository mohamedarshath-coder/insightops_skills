Run local dbt validation for model: $ARGUMENTS

$ARGUMENTS should be the model name (e.g. `fct_revenue_forecast`) or a Jira ticket ID (e.g. `SCRUM-26`) if output should be saved under the ticket folder.

This skill runs `dbt deps → dbt run → dbt test` in sequence, captures full stdout, and surfaces any failures with compiled SQL for engineer review.

---

## Step 1 — Resolve Model Name and Output Path

If $ARGUMENTS looks like a Jira ticket ID (contains a hyphen + digits, e.g. `SCRUM-26`):
- Ask the engineer which model to validate, or infer from recent git changes:
  ```bash
  git diff --name-only main..HEAD | grep "\.sql$"
  ```
- Output path: `tmp/dbt-output/$ARGUMENTS/`

If $ARGUMENTS is a model name:
- Output path: `tmp/dbt-output/<model_name>/`

Create the output directory:
```bash
mkdir -p tmp/dbt-output/$ARGUMENTS
```

---

## Step 2 — Install dbt Dependencies

Always run `dbt deps` first to ensure packages are up to date:

```bash
cd dbt && dbt deps --profiles-dir ~/.dbt
```

If this fails (missing packages, version conflicts):
- Show the full error
- Check `dbt/packages.yml` for mismatched versions
- Propose a fix and ask for engineer confirmation before retrying

---

## Step 3 — Compile First (fast sanity check)

```bash
cd dbt && dbt compile --select <model_name> --profiles-dir ~/.dbt
```

Review the compiled SQL at `dbt/target/compiled/analytics/models/<layer>/<model_name>.sql`.

Show the compiled SQL to the engineer. Check for:
- Unexpected `null` references
- Missing `ref()` or `source()` calls
- Syntax errors caught at compile time

If compile fails, **stop here** — fix the SQL before running.

---

## Step 4 — Run the Model

```bash
cd dbt && dbt run --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_run.txt
```

Show a summary of the run output. Report:
- Model name and materialization type
- Rows created / rows affected
- Elapsed time
- Any warnings

---

## Step 5 — Test the Model

```bash
cd dbt && dbt test --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_test.txt
```

---

## Step 6 — Handle Test Failures

If all tests pass: report success and proceed to Step 7.

If any test fails:

1. **Identify** the failing test name and type (`unique`, `not_null`, `accepted_values`, `relationships`)
2. **Show** the compiled test SQL from `dbt/target/compiled/analytics/tests/`
3. **Diagnose** the root cause:
   - `unique` failure → check for duplicate keys upstream, show the duplicates with:
     ```sql
     SELECT <key_col>, COUNT(*) FROM <model> GROUP BY 1 HAVING COUNT(*) > 1 LIMIT 20
     ```
   - `not_null` failure → show sample null rows, identify source of nulls
   - `accepted_values` failure → show unexpected values found
   - `relationships` failure → show orphaned keys
4. **Propose** a specific SQL fix with reasoning
5. **Ask the engineer**: *"This test is failing. Here is the proposed fix. Do you want me to apply it and re-run, or would you like to handle this differently?"*

**Do not re-run without explicit engineer approval.**

After applying the fix, loop back to Step 4.

---

## Step 7 — Row Count Validation

Run a quick sanity check on the output:

```
# Preferred — Snowflake MCP (native query, no Python subprocess)
mcp: snowflake_execute_query(
  query="SELECT COUNT(*) AS cnt FROM <SNOWFLAKE_DATABASE>.<SNOWFLAKE_SCHEMA>.<MODEL_NAME_UPPER>"
)

# Fallback — Python utility
python -c "
from python.utils.snowflake_conn import execute_query
rows = execute_query('SELECT COUNT(*) AS cnt FROM <MODEL_NAME_UPPER>')
print(f'Row count: {rows[0][\"cnt\"]:,}')
"
```

Also run a column inspection via Snowflake MCP:
```
mcp: snowflake_execute_query(
  query="SELECT column_name, data_type FROM information_schema.columns
         WHERE table_name = '<MODEL_NAME_UPPER>' ORDER BY ordinal_position"
)
```

Report: row count, column list with data types.

---

## Step 8 — Report

Show the engineer a clean summary:

```
✅ dbt Validation — <model_name>

  dbt deps   : OK
  dbt compile: OK
  dbt run    : OK  (<N> rows, <X>s)
  dbt test   : OK  (<N> tests passed)
  Row count  : <N>

  Output saved to:
    tmp/dbt-output/$ARGUMENTS/dbt_run.txt
    tmp/dbt-output/$ARGUMENTS/dbt_test.txt

  Ready for PR creation.
```

If there were failures that were fixed, list them:
```
  Fixes applied:
    - Added DISTINCT to dedup customer_id in final CTE
    - Added COALESCE for nullable spend_trend column
```
