Create Snowflake DDL and grants for this requirement: $ARGUMENTS

---

## Step 1 — Understand the Requirement

Parse $ARGUMENTS to determine what needs to be created:
- New table(s) → need DDL + grants
- New schema → need schema DDL + grants
- New warehouse → need warehouse DDL + grants
- New role → need role + privilege grants
- New stored procedure → need procedure DDL

If unclear, ask before writing any DDL.

---

## Step 2 — Check What Exists

Read the existing DDL files to avoid conflicts and follow naming conventions:
```bash
ls snowflake/ddl/
ls snowflake/grants/
ls snowflake/procedures/
```

Read the most relevant existing file to understand naming conventions and patterns.

---

## Step 3 — Write the DDL

Create `snowflake/ddl/<NN>_<descriptive_name>.sql` (use next sequential number).

Follow these rules:
- All keywords UPPERCASE
- All object names UPPERCASE
- Always use `CREATE <type> IF NOT EXISTS`
- Add `COMMENT = '...'` on warehouses, databases, schemas
- For tables: include `_LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()`
- For large tables: add `CLUSTER BY (...)` on the most common filter columns
- No spaces in names — use underscores

```sql
-- Template for a new table
CREATE TABLE IF NOT EXISTS <DATABASE>.<SCHEMA>.<TABLE_NAME> (
    <PK_COLUMN>     VARCHAR(36)    NOT NULL,
    <COL2>          VARCHAR(255),
    <AMOUNT_COL>    NUMBER(18, 2),
    <TS_COL>        TIMESTAMP_NTZ  NOT NULL,
    _LOADED_AT      TIMESTAMP_NTZ  DEFAULT CURRENT_TIMESTAMP()
);
```

---

## Step 4 — Write the Grants

Create or update `snowflake/grants/<descriptive_name>_grants.sql`.

Follow existing patterns from `snowflake/grants/role_setup.sql`:
- TRANSFORMER role → full write on staging, DDL on analytics
- ANALYST role → SELECT only on ANALYTICS.MARTS

```sql
-- Minimum grant pattern for a new table
GRANT SELECT, INSERT ON TABLE <DB>.<SCHEMA>.<TABLE> TO ROLE TRANSFORMER;
GRANT SELECT ON TABLE <DB>.<SCHEMA>.<TABLE> TO ROLE ANALYST;  -- only if it's a mart
```

---

## Step 5 — Write Procedure (if needed)

If the requirement involves a stored procedure, create `snowflake/procedures/<name>.sql`:
- Use `LANGUAGE SQL` or `LANGUAGE PYTHON` as appropriate
- Always `EXECUTE AS CALLER` unless escalated privileges are explicitly required
- Return a VARCHAR status message with row count
- Handle errors with `BEGIN ... EXCEPTION ... END`

---

## Step 6 — Validate Syntax

Snowflake DDL can be validated locally by checking:
- All referenced databases/schemas exist in `snowflake/ddl/01_warehouse_setup.sql`
- Column types are valid Snowflake types: `VARCHAR`, `NUMBER`, `BOOLEAN`, `TIMESTAMP_NTZ`, `VARIANT`, `ARRAY`, `OBJECT`
- No PostgreSQL-specific syntax (`SERIAL`, `RETURNING`, `ON CONFLICT`)

---

## Step 7 — Report

Show the user:
1. Files created/modified
2. Objects that will be created (with full qualified names)
3. Any manual steps required (e.g., must be run as ACCOUNTADMIN)
4. Suggested order of execution
