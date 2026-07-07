Add data quality checks for: $ARGUMENTS

$ARGUMENTS can be a DBT model name, a Snowflake table name, or a description of what to check.

---

## Step 1 — Locate the Target

If $ARGUMENTS is a DBT model name:
```bash
find dbt/models/ -name "$ARGUMENTS.sql"
cat dbt/models/<layer>/<ARGUMENTS>.sql
cat dbt/models/<layer>/<layer>.yml   # existing schema tests
```

If $ARGUMENTS is a Snowflake table:
```bash
grep -r "$ARGUMENTS" snowflake/ddl/
```

Read the existing definitions to understand current columns and any tests already in place.

---

## Step 2 — Audit Existing Tests

List what tests already exist on this model:
- `unique` / `not_null` on primary key?
- `accepted_values` on status/enum columns?
- `relationships` to upstream models?
- Any `dbt_expectations` tests?

Identify gaps — which columns have no tests? Which business rules aren't validated?

---

## Step 3 — Add DBT Schema Tests

Update `dbt/models/<layer>/<layer>.yml` for the target model.

Standard test checklist:
```yaml
columns:
  - name: <primary_key>
    tests: [unique, not_null]

  - name: <foreign_key>
    tests:
      - not_null
      - relationships:
          to: ref('<parent_model>')
          field: <pk_field>

  - name: <status_column>
    tests:
      - accepted_values:
          values: ['value1', 'value2']

  - name: <amount_column>
    tests:
      - dbt_expectations.expect_column_values_to_be_between:
          min_value: 0
      - not_null

  - name: <date_column>
    tests:
      - dbt_expectations.expect_column_values_to_be_between:
          min_value: "'2020-01-01'"
          max_value: "current_date()"
```

Model-level tests (add under model, not column):
```yaml
models:
  - name: <model>
    tests:
      - dbt_utils.equal_rowcount:
          compare_model: ref('<expected_same_grain_model>')
      - dbt_expectations.expect_table_row_count_to_be_between:
          min_value: 1
```

---

## Step 4 — Add Python Data Quality Checks

For runtime checks (not just test-time), update `scripts/nightly_quality_checks.py`:

```python
# Add to SUITE list in scripts/nightly_quality_checks.py
check_not_null("<SCHEMA>.<TABLE>", "<column>"),
check_unique("<SCHEMA>.<TABLE>",   "<pk_column>"),
check_freshness("<SCHEMA>.<TABLE>","<ts_column>", max_hours=25),
```

If the table needs a custom check not covered by `check_not_null / check_unique / check_freshness`, add it to `python/transformation/data_quality.py` first, then add a test in `python/tests/test_data_quality.py`.

---

## Step 5 — Run the New Tests

```bash
cd dbt && dbt test --select $ARGUMENTS --profiles-dir ~/.dbt
```

If any tests fail:
- Investigate the root cause (is the data actually bad, or is the test wrong?)
- If data is bad: create a separate ticket to fix the upstream issue; add `warn_if: ">0"` to the test temporarily
- If test is wrong: fix the threshold or values list

---

## Step 6 — Report

Tell the user:
1. How many tests existed before vs after
2. Which tests passed / failed on first run
3. Any data quality issues discovered (worth a new ticket?)
4. Whether anything was added to `nightly_quality_checks.py`
