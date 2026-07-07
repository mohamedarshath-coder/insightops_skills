# Databricks notebook source
# MAGIC %md
# MAGIC # Notify Pipeline Failure (InsightOps)
# MAGIC Runs only when an upstream task fails (`run_if: AT_LEAST_ONE_FAILED`).
# MAGIC Fires a GitHub `repository_dispatch` event so the InsightOps self-healing
# MAGIC workflow (.github/workflows/pipeline_failure_handler.yml) analyzes the
# MAGIC failure and opens a fix PR + Jira bug + Slack alert — no AWS infra needed.

# COMMAND ----------

import json
import urllib.request

import dbutils  # noqa: F401 - provided by Databricks runtime

# COMMAND ----------

dbutils.widgets.text("github_repo", "your-org/ai-sdlc", "GitHub repo (owner/name)")
dbutils.widgets.text("secrets_scope", "insightops", "Databricks secrets scope")
dbutils.widgets.text("job_name", "daily_analytics_pipeline", "Job name")

GITHUB_REPO = dbutils.widgets.get("github_repo")
SECRETS_SCOPE = dbutils.widgets.get("secrets_scope")
JOB_NAME = dbutils.widgets.get("job_name")

# COMMAND ----------

# Run context — job/run ids come from the runtime, token from a secrets scope
GITHUB_TOKEN = dbutils.secrets.get(scope=SECRETS_SCOPE, key="github_token")

context = json.loads(
    dbutils.notebook.entry_point.getDbutils().notebook().getContext().toJson()
)
tags = context.get("tags", {})
run_id = tags.get("multitaskParentRunId") or tags.get("runId", "unknown")
job_id = tags.get("jobId", "unknown")

# COMMAND ----------

payload = json.dumps(
    {
        "event_type": "databricks-job-failure",
        "client_payload": {
            "source": "databricks",
            "job_name": JOB_NAME,
            "job_id": str(job_id),
            "run_id": str(run_id),
        },
    }
).encode("utf-8")

request = urllib.request.Request(
    f"https://api.github.com/repos/{GITHUB_REPO}/dispatches",
    data=payload,
    method="POST",
    headers={
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    },
)
with urllib.request.urlopen(request) as response:
    # GitHub returns 204 No Content on success
    print(f"repository_dispatch sent: HTTP {response.status}")

dbutils.notebook.exit(f"dispatched databricks-job-failure for run {run_id}")
