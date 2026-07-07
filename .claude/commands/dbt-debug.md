Debug this DBT failure: $ARGUMENTS

$ARGUMENTS can be: a model name, a test name, an error message, or "all" to triage the full run log.

---

## Step 1 — Reproduce the Failure

If a model name was given:
```bash
cd dbt && dbt run --select $ARGUMENTS --profiles-dir ~/.dbt 2>&1 | tail -50
```

If a test name was given:
```bash
cd dbt && dbt test --select $ARGUMENTS --profiles-dir ~/.dbt 2>&1 | tail -50
```

Capture the full error output — do not truncate it.

---

## Step 2 — Classify the Error

| Error type | How to identify | Fix approach |
|-----------|----------------|--------------|
| Compilation error | `Compilation Error`, `Jinja` in trace | Read the model SQL, fix Jinja syntax or missing `{{ ref() }}` |
| SQL syntax error | `SQL compilation error` from Snowflake | Look at `dbt/target/compiled/<model>.sql`, fix the SQL |
| Unique key violation | `unique` test failure | Count duplicates with the query below |
| Not null violation | `not_null` test failure | Find where nulls are introduced upstream |
| Relation not found | `object '<table>' does not exist` | Check source definition in `sources.yml` or upstream model name |
| Permission error | `Insufficient privileges` | Check Snowflake role grants in `snowflake/grants/` |
| Stale incremental | wrong results but no error | Run `dbt run --full-refresh --select <model>` |

---

## Step 3 — Investigate

**For unique key violations:**
```sql
-- Find duplicates in the compiled model output
SELECT <unique_key>, COUNT(*) as cnt
FROM <schema>.<model_name>
GROUP BY 1
HAVING cnt > 1
ORDER BY cnt DESC
LIMIT 20;
```

**For not null violations:**
```sql
-- Trace where nulls come from
SELECT COUNT(*) FILTER (WHERE <column> IS NULL) as nulls,
       COUNT(*) as total
FROM <upstream_model>;
```

**For compilation errors:**
- Read the model file: `cat dbt/models/<layer>/<model>.sql`
- Look at compiled SQL: `cat dbt/target/compiled/analytics/models/<layer>/<model>.sql`
- Check that all `{{ ref('...') }}` and `{{ source('...') }}` names exist

**For relation not found:**
```bash
# List all sources defined
grep -A3 "name:" dbt/models/sources.yml

# List all models
find dbt/models/ -name "*.sql" | sed 's|.*/||' | sed 's|\.sql||'
```

---

## Step 4 — Fix

Edit the model SQL or schema YAML to resolve the root cause.

- For duplicate keys: add a `ROW_NUMBER()` dedup CTE or fix upstream join
- For not nulls: add `COALESCE()` or filter with a comment explaining why
- For compilation: fix the Jinja/SQL and verify with `dbt compile --select <model>`
- Do NOT suppress tests with `--store-failures` without fixing the underlying data issue

---

## Step 5 — Verify Fix

```bash
cd dbt && dbt run --select $ARGUMENTS --profiles-dir ~/.dbt
cd dbt && dbt test --select $ARGUMENTS --profiles-dir ~/.dbt
```

Both must pass cleanly.

---

## Step 6 — Report

Tell the user:
1. What the root cause was
2. What you changed and why
3. Whether any upstream data issues were found that need a separate ticket 
