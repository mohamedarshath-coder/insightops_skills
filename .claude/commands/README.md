# AI-SDLC Project Skills (Slash Commands)

These are project-specific slash commands available in Claude Code.
Invoke with `/command-name [arguments]` from any Claude Code session in this repo.

## Full Workflow

| Command | Arguments | What it does |
|---------|-----------|--------------|
| `/jira-ticket` | `SCRUM-XX` | **Full end-to-end**: read ticket → explore → clarify → branch → implement → test → PR → review → merge → update Jira + Confluence |

## Layer-Specific Skills

| Command | Arguments | What it does |
|---------|-----------|--------------|
| `/dbt-new-model` | `<requirement description>` | Create a new DBT model (staging/intermediate/mart) with schema YAML and tests |
| `/dbt-debug` | `<model name or error>` | Diagnose and fix a failing DBT model or test |
| `/snowflake-setup` | `<requirement description>` | Write DDL + grants for new Snowflake objects |
| `/databricks-notebook` | `<requirement description>` | Create a PySpark notebook with widgets and job config |
| `/python-script` | `<requirement description>` | Write a Python script + unit tests following repo conventions |
| `/data-quality` | `<model or table name>` | Audit and add DBT tests + nightly quality checks |

## Git / CI / Deploy

| Command | Arguments | What it does |
|---------|-----------|--------------|
| `/pr-create` | `SCRUM-XX` | Create a PR linked to Jira with auto-filled title/body |
| `/pr-review` | `<PR number>` | Full code review against all layer standards |
| `/deploy` | `staging` or `prod` | Trigger deploy workflow, monitor, run smoke tests |
| `/release` | `patch` / `minor` / `major` | Cut a semver release, trigger prod deploy with approval gate |
| `/debug-pipeline` | `<run URL or error>` | Triage any CI/CD, DBT, Databricks, or Python failure |
| `/pipeline-heal` | `<run ID>` | InsightOps escalation path: heal a failed dbt run the automated healer couldn't fix |

## Typical Flows

**New feature from Jira:**
```
/jira-ticket SCRUM-XX
```

**Fix a broken DBT model:**
```
/dbt-debug fct_orders
```

**Add DQ checks after code review:**
```
/data-quality dim_customers
```

**Deploy after review:**
```
/deploy staging
/deploy prod
```

**Cut a patch release:**
```
/release patch
```
