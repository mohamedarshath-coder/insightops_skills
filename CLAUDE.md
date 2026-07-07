# AI-SDLC: Automated Software Development Lifecycle

## Project Overview

This is a data platform for e-commerce analytics built on Snowflake + DBT + Databricks + Python.
The repo supports a fully automated SDLC where Claude Code drives work from Jira ticket to merged PR.

## Tech Stack

| Layer | Tool |
|-------|------|
| Data Warehouse | Snowflake |
| Transformation | DBT (dbt-core + dbt-snowflake) |
| Big Data / ETL | Databricks (PySpark) |
| Orchestration | Databricks Workflows / GitHub Actions |
| Language | Python 3.11+ |
| CI/CD | GitHub Actions |
| Project Tracking | Jira |
| Documentation | Confluence |

## Repository Structure

```
ai-sdlc/
├── dbt/                    # DBT project (Snowflake transformations)
│   ├── models/
│   │   ├── staging/        # Raw → cleaned, one-to-one with source tables
│   │   ├── intermediate/   # Business logic joins/aggregations
│   │   └── marts/          # Final analytical models (facts + dims)
│   ├── macros/             # Reusable Jinja macros
│   ├── tests/              # Custom data tests
│   ├── seeds/              # Static reference data CSVs
│   └── analyses/           # Ad-hoc SQL analyses
├── databricks/
│   ├── notebooks/          # PySpark notebooks (ingestion, transform, analytics)
│   └── jobs/               # Databricks job configs (YAML)
├── snowflake/
│   ├── ddl/                # Table / schema DDL
│   ├── procedures/         # Stored procedures
│   └── grants/             # RBAC scripts
├── python/
│   ├── ingestion/          # Source → raw ingestion scripts
│   ├── transformation/     # Pandas/PySpark transformations
│   ├── utils/              # Shared utilities (logging, secrets, connections)
│   └── tests/              # Unit tests (pytest)
├── sql/                    # Ad-hoc and report SQL
├── .github/workflows/      # CI/CD pipelines
├── workflow/               # AI-SDLC helper scripts (Jira, Confluence, Git)
├── scripts/                # Dev convenience scripts
├── .env.example            # Required environment variables
├── requirements.txt        # Python dependencies
└── Makefile                # Common dev tasks
```

## Environment Setup

```bash
# 1. Copy env template and fill in secrets
cp .env.example .env

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Configure DBT profile
cp dbt/profiles.yml.example ~/.dbt/profiles.yml
# Edit with your Snowflake credentials

# 4. Verify connections
make check-connections
```

## Common Commands

```bash
make dbt-run           # dbt run (all models)
make dbt-test          # dbt test
make dbt-docs          # generate + serve docs
make py-test           # pytest python/tests/
make lint              # flake8 + sqlfluff
make ci                # full local CI check
```

---

## AI-SDLC: End-to-End Workflow

When given a Jira ticket ID (e.g., `SCRUM-XX`), follow these steps **in order**.
Ask for clarification at step 3 if requirements are ambiguous before writing any code.

### Step 1 — Read the Jira Ticket

```bash
python workflow/jira_workflow.py get-ticket SCRUM-XX
```

Extract:
- Summary (title)
- Description (full requirements)
- Acceptance criteria
- Labels / components (tells you which layer: dbt/databricks/python/sql)
- Priority and linked tickets

### Step 2 — Explore the Local Repo

Understand what already exists that's relevant:
- DBT models that might need to be modified
- Python scripts related to the feature
- Existing tests to extend
- CI/CD pipeline affected

### Step 3 — Clarify (if needed)

If requirements are ambiguous, **stop and ask the user** before proceeding.
Common things to clarify:
- Source table names / column names not specified
- Unclear business logic
- Performance requirements (affects Snowflake clustering, Databricks job sizing)
- Whether a new model is needed vs modifying an existing one

### Step 4 — Create a Feature Branch

```bash
# Branch naming: <jira-id>/<short-description>
git checkout -b SCRUM-XX/add-customer-ltv-model
```

### Step 5 — Implement Changes

Follow layer-specific conventions:

**DBT model:**
- Staging models in `dbt/models/staging/` — prefix `stg_`
- Intermediate in `dbt/models/intermediate/` — prefix `int_`
- Mart models in `dbt/models/marts/` — prefix `fct_` or `dim_`
- Always add a `.yml` schema file with column descriptions + tests
- Use `{{ ref() }}` for model references, `{{ source() }}` for raw sources

**Python script:**
- Add to appropriate subfolder under `python/`
- Follow existing patterns in `python/utils/` for logging and connections
- Type hints required on all public functions
- Use `python/utils/logger.py` for logging (not print)
- Use `python/utils/snowflake_conn.py` for Snowflake connections
- Always run `black` + `isort` + `flake8 --max-line-length=120` before committing
- Always add a unit test in `python/tests/test_<script_name>.py` — mock all Snowflake calls
- If the script connects to Snowflake: also add an integration test in `python/tests/test_<script_name>_integration.py`
  - Mark all integration test classes/functions with `@pytest.mark.integration`
  - Integration tests must verify: table exists, data is non-empty, no null primary keys, business logic correct
  - Integration tests run automatically in CI via `pytest python/tests/ -m integration`
- Do NOT add integration tests if the script does not connect to Snowflake

**Databricks notebook:**
- Add to `databricks/notebooks/<layer>/`
- Export as `.py` (Databricks source format)
- Parameterize with `dbutils.widgets`

**Snowflake DDL:**
- Add to `snowflake/ddl/`
- Include `IF NOT EXISTS` guards
- Add corresponding grant in `snowflake/grants/`

### Step 6 — Run Local Tests

```bash
# DBT changes
make dbt-run           # must succeed
make dbt-test          # must pass

# Python changes
make py-test           # must pass

# Full check
make ci
```

### Step 7 — Commit and Push

```bash
git add <specific files>
git commit -m "SCRUM-XX: <description of change>"
git push -u origin SCRUM-XX/add-customer-ltv-model
```

### Step 8 — Create Pull Request

```python
python workflow/git_workflow.py create-pr \
  --branch SCRUM-XX/add-customer-ltv-model \
  --jira-id SCRUM-XX
```

PR title format: `[SCRUM-XX] <short description>`
PR body: auto-generated from Jira ticket + changes summary.

### Step 9 — Review PR

```python
python workflow/git_workflow.py review-pr --pr-number <N>
```

Check:
- All CI checks pass
- No hardcoded credentials
- DBT tests cover new columns
- SQL follows style guide (sqlfluff)

### Step 10 — Merge PR

Only merge when:
- All CI checks green
- PR has been reviewed (or self-reviewed for solo work)

```python
python workflow/git_workflow.py merge-pr --pr-number <N>
```

### Step 11 — Update Jira & Confluence

```bash
# Transition ticket to Done + add comment
python workflow/jira_workflow.py transition SCRUM-XX Done
python workflow/jira_workflow.py comment SCRUM-XX "Implemented in PR #<N>. Merged to main."

# Create/update Confluence page (space key is OOP — "DATA" space does not exist)
python workflow/confluence_workflow.py upsert-page \
  --space OOP \
  --title "SCRUM-XX: <summary>" \
  --jira-id SCRUM-XX \
  --pr-number <N> \
  --summary "<one-line summary>" \
  --description "<what was built>" \
  --changes "<files changed>"
```

**Note:** Confluence space key is `OOP` (not `DATA`). The `DATA` space does not exist in this org.

---

## Code Conventions

### DBT
- Use `{{ config(materialized='incremental') }}` for fact tables > 1M rows
- Incremental strategy: `merge` with a `unique_key`
- All models need `description` in `.yml` file
- Mandatory tests: `not_null` + `unique` on primary keys

### Python
- Type hints required on all public functions
- Use `python/utils/logger.py` for logging (not print)
- Use `python/utils/snowflake_conn.py` for Snowflake connections
- Always run `black` + `isort` + `flake8 --max-line-length=120` before committing
- Unit tests live in `python/tests/test_<name>.py` — always mock Snowflake
- Integration tests live in `python/tests/test_<name>_integration.py` — use `@pytest.mark.integration`
- Integration tests required when script connects to Snowflake
- Integration tests excluded from CI unit test run via `addopts = "-m 'not integration'"` in pyproject.toml
- Integration tests run separately in CI via `pytest python/tests/ -m integration` with real Snowflake credentials

### SQL (ad-hoc)
- All keywords UPPERCASE
- Use CTEs over subqueries
- sqlfluff dialect: `snowflake`

### Git
- Branch: `<JIRA-ID>/<kebab-case-description>`
- Commit: `<JIRA-ID>: <imperative description>`
- PR title: `[<JIRA-ID>] <description>`

---

## CI/CD Pipelines

| Workflow | Trigger | What it does |
|----------|---------|--------------|
| `ci.yml` | PR open/push | Lint, pytest, dbt parse |
| `deploy_staging.yml` | Push to main | dbt run + test on staging |
| `deploy_prod.yml` | Manual (`workflow_dispatch`) | dbt run + test + smoke test on prod |
| `dbt_prod.yml` | Manual / reusable call | dbt run + test (reusable, called by deploy_prod) |
| `reusable_dbt.yml` | Called by other workflows | Shared dbt run + test logic |
| `databricks_deploy.yml` | Push to main | Deploy Databricks jobs (skips if secrets not set) |
| `pr_review.yml` | PR open | Auto-comment with review checklist |
| `security_scan.yml` | PR/push to main + weekly | Secret detection + dependency audit |
| `nightly_tests.yml` | Daily 2 AM UTC / manual | Full dbt regression test suite |
| `dbt_docs.yml` | Manual (`workflow_dispatch`) | Generate + publish dbt docs to GitHub Pages |
| `release.yml` | Manual (`workflow_dispatch`) | Bump version + create GitHub release |

---

## MCP Integrations (configure in Claude Code settings)

Once you configure MCP servers, the following are available:
- **Jira MCP** — read/write Jira tickets directly
- **Confluence MCP** — read/write Confluence pages
- **Snowflake MCP** — query Snowflake inline
- **GitHub MCP** — PR/issue management

Until MCPs are configured, use the `workflow/` Python scripts as fallback.
