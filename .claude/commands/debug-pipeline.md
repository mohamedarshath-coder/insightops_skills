Debug failing pipeline: $ARGUMENTS

$ARGUMENTS can be: a GitHub Actions run URL, a Databricks job name/run ID, a DBT model name, or a description of the failure.

---

## Step 1 — Identify the Failure Source

Based on $ARGUMENTS, determine where the failure is:

| Source | How to investigate |
|--------|-------------------|
| GitHub Actions | `gh run view <run-id>` or open URL |
| DBT model | `make dbt-run` and read error |
| Databricks job | Check job run output in workspace |
| Snowflake query | Check query history in Snowflake UI |
| Python script | Read traceback, check logs |
| InsightOps auto-fix PR exists / "Manual Review Required" Slack alert | Run `/pipeline-heal <run-id>` |

---

## Step 2 — Get the Full Error

**GitHub Actions failure:**
```bash
gh run view <run-id> --log-failed
```

**DBT failure:**
```bash
cd dbt && dbt run --select <model> --profiles-dir ~/.dbt 2>&1
# Also check:
cat dbt/logs/dbt.log | tail -100
```

**Python script failure:**
```bash
python <script.py> 2>&1 | tail -50
```

Read the FULL error including stack trace — do not guess from a partial message.

---

## Step 3 — Triage by Error Category

### DBT errors
→ Use `/dbt-debug <model_name>` skill for detailed DBT debugging

### Python / import errors
- `ModuleNotFoundError` → missing package, run `pip install -r requirements.txt`
- `EnvironmentError: Required env var` → `.env` file missing key, check `.env.example`
- `AttributeError` / `KeyError` → logic bug, read the traceback line

### Snowflake connection errors
- `250001: Could not connect` → check `SNOWFLAKE_ACCOUNT` format (`account.region`)
- `390100: IP not whitelisted` → add runner IP to Snowflake network policy
- `002003: SQL compilation error` → object doesn't exist, check schema/table names

### Databricks errors
- `RESOURCE_DOES_NOT_EXIST` → cluster ID or job ID wrong in config
- `INVALID_PARAMETER_VALUE` → widget parameter type mismatch
- `SparkException` → PySpark logic error, read the Java stack trace for the root cause line

### GitHub Actions errors
- `Process completed with exit code 1` → read step output above it
- `Resource not accessible by integration` → missing `permissions:` on workflow job
- `Secret not found` → secret name mismatch or wrong environment scope

---

## Step 4 — Reproduce Locally

Try to reproduce the failure locally before fixing:
```bash
# For DBT
cd dbt && dbt run --select <model> --profiles-dir ~/.dbt

# For Python
PYTHONPATH=. python <script.py>

# For CI lint
make lint

# For tests
make py-test
```

---

## Step 5 — Fix

Make the minimal change to resolve the root cause. Do not refactor surrounding code.

After fixing:
```bash
make ci   # full local CI check must pass
```

---

## Step 6 — Prevent Recurrence

For every fix, assess: "Could this happen again?"
- Missing test → add a test
- Missing env var → add to `.env.example`
- Missing dependency → add to `requirements.txt`
- Flaky Snowflake query → add retry logic in `python/utils/snowflake_conn.py`
- CI step missing → add to the appropriate workflow

---

## Step 7 — Report

Tell the user:
1. Root cause (one clear sentence)
2. What you changed
3. Recurrence prevention added
4. Whether a separate ticket is needed for a deeper fix
