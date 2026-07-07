Heal a failed dbt pipeline run using the InsightOps toolkit: $ARGUMENTS

$ARGUMENTS is a GitHub Actions run ID (or URL) of a failed CI / Nightly Full Regression run — usually taken from a "Manual Review Required" Slack alert posted by the automated healer.

This skill is the **human-in-the-loop escalation path**. The automated path (`.github/workflows/pipeline_failure_handler.yml`) already ran DET + LLM analysis and either opened a fix PR or escalated. Your job is to handle what it couldn't.

---

## Step 1 — Fetch the failed run's artifacts

```bash
gh run download <run-id> --pattern "dbt-artifacts-*" --dir dbt/target
gh run view <run-id> --log-failed > failed_run.log
```

If artifacts are missing (e.g. the failure was in `dbt parse`), regenerate locally: `cd dbt && dbt deps && dbt parse`.

## Step 2 — Show the automated healer's reasoning

```bash
python -m insightops.orchestrator --run-id <run-id> \
  --manifest dbt/target/manifest.json \
  --run-results dbt/target/run_results.json \
  --log-file failed_run.log \
  --dry-run
```

Read the report: root causes (after UpstreamFilter), proposed DET fixes, and escalation reasons. Also check `.insightops/seen_errors.json` for prior sightings of the same fingerprint, and look for an existing open `insightops-fix-*` PR (`gh pr list --search "head:insightops-fix"`) — don't duplicate one.

## Step 3 — Reason about the escalated failures yourself

For each escalated model (pure column deletion, CAST-obscured rename, low-confidence LLM result):

1. Read the broken model SQL and its upstream models (`{{ ref() }}` targets — see `dbt/target/manifest.json` `depends_on`).
2. Compare the upstream's previous version: `git show HEAD~1:dbt/models/<layer>/<model>.sql`.
3. Determine the correct fix — re-derive a dropped formula, correct the reference, or (for a genuinely deleted business column) decide with the user whether to remove the downstream reference or restore the upstream column.
4. Apply the **minimal** edit. Never touch upstream models to fix a downstream error; never comment out a column.

## Step 4 — Validate

```bash
cd dbt && dbt run --select <model>+ && dbt test --select <model>+
```

For staging (view) models also run a smoke query (views evaluate lazily):
`python -c "from python.utils.snowflake_conn import execute_query; print(execute_query('SELECT COUNT(*) FROM <schema>.<MODEL> LIMIT 1'))"`

## Step 5 — Ship

Follow repo conventions (CLAUDE.md):

1. Branch: `insightops-fix-<run-id>-manual` (or `SCRUM-XX/...` if a ticket already exists).
2. Create a Jira bug if the automated run didn't:
   `python workflow/jira_workflow.py create-issue --summary "..." --description "..." --label insightops --label manual-heal`
3. Commit `<JIRA-KEY>: <imperative description>`, push, then open the PR with `python workflow/git_workflow.py create-pr --branch <branch> --jira-id <JIRA-KEY>` (PR body must include the SCRUM-XXX ref, a `<details>` block with dbt run/test output — `pr-body-check` enforces this).
4. Post the resolution to Slack:
   `python workflow/slack_workflow.py alert --run-id <run-id> --severity MEDIUM --model <model> --text "Manually healed" --pr-url <url> --jira-key <KEY>`
5. Update `.insightops/seen_errors.json` status for the fingerprint to `open` with the PR number (include the file in the PR).

## Step 6 — Report

Tell the user: root cause, why automation escalated it, what you changed, and the PR/Jira/Slack links.
