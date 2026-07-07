Deploy to environment: $ARGUMENTS

$ARGUMENTS format: `staging` | `prod` | `prod --version v1.2.0` | `prod --select fct_orders`

---

## Step 1 — Parse Arguments

Extract:
- Environment: `staging` or `prod`
- Version tag (optional, prod only)
- DBT model selector (optional)

---

## Step 2 — Pre-deploy Checks

```bash
# Confirm main branch is clean and up to date
git fetch origin
git status

# Run local CI check
make ci
```

For production deploys, also confirm:
- Staging smoke tests passed recently (check GitHub Actions tab)
- No open incident issues labeled `production`

---

## Step 3 — Staging Deploy

If environment is `staging`, trigger the GitHub Actions deploy workflow via PyGitHub:

```python
import os
from github import Auth, Github
g = Github(auth=Auth.Token(os.environ['GITHUB_TOKEN']))
repo = g.get_repo(os.environ['GITHUB_REPO'])
workflow = repo.get_workflow('deploy_staging.yml')
workflow.create_dispatch(ref='main')
print('Staging deploy triggered. Check GitHub Actions for progress.')
```

Then watch the run:
```python
import time
runs = list(workflow.get_runs())[:1]
if runs:
    run = runs[0]
    print(f'Run ID: {run.id} | URL: {run.html_url}')
    while run.status != 'completed':
        time.sleep(30)
        run = repo.get_workflow_run(run.id)
        print(f'Status: {run.status}')
    print(f'Result: {run.conclusion}')
```

---

## Step 4 — Production Deploy

If environment is `prod`:

**Requires manual approval in GitHub Actions.**

Trigger via PyGitHub:
```python
import os
from github import Auth, Github
g = Github(auth=Auth.Token(os.environ['GITHUB_TOKEN']))
repo = g.get_repo(os.environ['GITHUB_REPO'])
workflow = repo.get_workflow('deploy_prod.yml')
workflow.create_dispatch(
    ref='main',
    inputs={
        'version': os.environ.get('VERSION', ''),
        'dbt_select': os.environ.get('DBT_SELECT', ''),
        'skip_smoke_test': 'false',
    }
)
print('Production deploy triggered. Approve the environment gate in GitHub Actions.')
print(f'Actions URL: https://github.com/{os.environ["GITHUB_REPO"]}/actions')
```

---

## Step 5 — Verify Deploy

**Staging:**
```bash
python scripts/smoke_test.py --env staging
```

**Production:**
```bash
python scripts/smoke_test.py --env prod
```

---

## Step 6 — Rollback (if smoke test fails)

Find the last good tag and re-deploy:
```python
import os
from github import Auth, Github
g = Github(auth=Auth.Token(os.environ['GITHUB_TOKEN']))
repo = g.get_repo(os.environ['GITHUB_REPO'])
tags = list(repo.get_tags())[:5]
for t in tags:
    print(t.name, t.commit.sha[:7])
# Then re-trigger deploy_prod.yml with the previous version tag
```

Or for a DBT-only rollback:
```bash
cd dbt && dbt run --select <affected_model> --full-refresh --profiles-dir ~/.dbt
```

---

## Report

Tell the user:
1. Deploy triggered (with Actions run URL)
2. Smoke test result
3. Any failures and what to do about them
