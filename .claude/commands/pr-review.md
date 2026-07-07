Review pull request: $ARGUMENTS

$ARGUMENTS is a PR number (e.g. 42) or a branch name.

---

## Step 1 — Get PR Details

```bash
python workflow/git_workflow.py review-pr --pr-number $ARGUMENTS
```

Also fetch the full diff via PyGitHub (gh CLI not available):
```python
from github import Auth, Github
import os
g = Github(auth=Auth.Token(os.environ['GITHUB_TOKEN']))
repo = g.get_repo(os.environ['GITHUB_REPO'])
pr = repo.get_pull(<PR-number>)
for f in pr.get_files():
    print(f.filename, f.status, f'+{f.additions}/-{f.deletions}')
```

---

## Step 2 — Check CI Status

All of these must be green before approving:
- `CI Passed` (lint + tests + dbt parse)
- `Security Scan` (TruffleHog + Bandit + pip-audit)

If any are failing, diagnose and report what needs to be fixed.

---

## Step 3 — Review the Diff

Examine every changed file against these standards:

### DBT models
- [ ] Model name follows convention (`stg_`, `int_`, `fct_`, `dim_`)
- [ ] Uses `{{ ref() }}` / `{{ source() }}` — no hardcoded table names
- [ ] Schema YAML updated with all new columns
- [ ] New columns have appropriate tests (`unique`, `not_null`, `accepted_values`)
- [ ] PII columns (email, name, phone, address, SSN, IP, device ID) have `meta: {pii: true}` in schema YAML
- [ ] Incremental models have `unique_key` and correct strategy
- [ ] No `SELECT *` in marts (explicit column list)

### Python
- [ ] Type hints on all public functions
- [ ] Uses `python/utils/logger.py` — no bare `print()`
- [ ] Uses `python/utils/config.py` for env vars — no `os.environ["KEY"]` directly
- [ ] Unit tests added for new functions
- [ ] Tests mock at the boundary (`execute_query`, not Snowflake connector)

### Databricks
- [ ] All parameters are `dbutils.widgets` — no hardcoded paths/tables
- [ ] `badRecordsPath` set for ingestion writes
- [ ] Job YAML updated if new notebook should be scheduled

### Snowflake DDL
- [ ] `IF NOT EXISTS` on all DDL
- [ ] Grant file created/updated
- [ ] No `DROP` or `TRUNCATE` without explicit comment explaining why

### General
- [ ] No `.env` or secret files touched
- [ ] No `TODO` comments left in code
- [ ] Jira ticket ID in PR title `[SCRUM-XX]`
- [ ] PR description explains WHY (not just what)

---

## Step 4 — Read Key Changed Files Fully

For each changed file, read it completely and check for:
- Logic errors (off-by-one in date ranges, wrong join type)
- Missing edge cases (nulls, empty strings, negative numbers)
- Performance concerns (missing LIMIT on large scans, Cartesian joins)
- Security issues (SQL injection via string interpolation, secrets in logs)

---

## Step 5 — Summarize Review

Report findings in this format:

**PR #$ARGUMENTS Review**

✅ Approved / ⚠️ Changes requested / ❌ Blocked

**Blockers (must fix before merge):**
- ...

**Suggestions (non-blocking):**
- ...

**Looks good:**
- ...
