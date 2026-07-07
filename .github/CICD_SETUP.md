# CI/CD Setup Guide

## GitHub Environments

Create these three environments in **Settings → Environments**:

| Environment | Protection | Notes |
|-------------|-----------|-------|
| `staging`   | None (auto-deploy on merge to main) | |
| `production` | **Required reviewers** — add yourself | Manual approval gate |
| `github-pages` | None | For DBT docs publishing |

---

## Required Secrets

### Repository-level secrets (Settings → Secrets → Actions)

| Secret | Description |
|--------|-------------|
| `SNOWFLAKE_ACCOUNT` | Staging Snowflake account (e.g. `xy12345.us-east-1`) |
| `SNOWFLAKE_USER` | Staging Snowflake user |
| `SNOWFLAKE_PASSWORD` | Staging Snowflake password |
| `DATABRICKS_HOST_STAGING` | Staging Databricks workspace URL |
| `DATABRICKS_TOKEN_STAGING` | Staging Databricks PAT |

### `production` environment secrets (Settings → Environments → production → Secrets)

| Secret | Description |
|--------|-------------|
| `SNOWFLAKE_ACCOUNT_PROD` | Production Snowflake account |
| `SNOWFLAKE_USER_PROD` | Production Snowflake user |
| `SNOWFLAKE_PASSWORD_PROD` | Production Snowflake password |
| `DATABRICKS_HOST_PROD` | Production Databricks workspace URL |
| `DATABRICKS_TOKEN_PROD` | Production Databricks PAT |

### Optional secrets

| Secret | Description |
|--------|-------------|
| `SLACK_WEBHOOK` | Slack webhook for deploy notifications |

---

## Branch Protection Rules

In **Settings → Branches → Add rule** for `main`:

- [x] Require a pull request before merging
- [x] Require status checks to pass — add: **CI Passed**
- [x] Require branches to be up to date before merging
- [x] Do not allow bypassing the above settings

---

## Workflow Overview

```
Feature Branch
│
├─── PR opened/updated
│    ├── ci.yml            — Lint + Python tests (matrix 3.11/3.12) + DBT parse
│    ├── security_scan.yml — TruffleHog + Bandit + pip-audit + hardcoded-cred check
│    └── pr_review.yml     — Auto-posts layer-specific review checklist
│
└─── Merged to main
     ├── deploy_staging.yml      — DBT run+test (staging) + Databricks deploy + smoke test
     ├── databricks_deploy.yml   — Databricks job sync (when databricks/ changes)
     └── dbt_docs.yml            — Generate DBT docs → GitHub Pages (when dbt/ changes)

Manual triggers (Actions tab)
├── deploy_prod.yml     — Production deploy with approval gate (bump version input)
├── release.yml         — Bump semver, create GitHub release → triggers deploy_prod.yml
├── nightly_tests.yml   — Run anytime against staging or prod
└── databricks_deploy.yml — Deploy a specific job or all jobs to staging/prod

Scheduled
└── nightly_tests.yml  — 2 AM UTC daily — full regression + data quality
    security_scan.yml  — Monday 6 AM UTC — deep security scan
```

---

## Reusable Workflow

`reusable_dbt.yml` is called by `deploy_staging.yml`, `deploy_prod.yml`, and `nightly_tests.yml`.
It accepts:
- `target` — DBT target name
- `dbt_select` — model selector (blank = all)
- `run_freshness` — whether to run source freshness check

---

## DBT Docs

After first merge to main, enable GitHub Pages:
**Settings → Pages → Source → GitHub Actions**

Your docs will be live at: `https://<org>.github.io/<repo>/`

---

## Adding a New Workflow

1. Create `.github/workflows/<name>.yml`
2. If it deploys to an environment, add `environment: staging` or `environment: production`
3. If it needs Snowflake, inherit secrets from `reusable_dbt.yml` or pass them explicitly
4. Update the diagram in this file
