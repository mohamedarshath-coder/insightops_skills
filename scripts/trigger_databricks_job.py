"""Trigger the daily analytics Databricks pipeline and wait for completion.

Usage:
  python scripts/trigger_databricks_job.py --env staging --wait
  python scripts/trigger_databricks_job.py --env prod --no-wait
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parents[1]))
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

JOB_NAME_PATTERN = "daily_analytics_pipeline"
POLL_INTERVAL = 30  # seconds between status checks
TIMEOUT = 3600  # 1 hour max wait


def get_client():
    try:
        from databricks.sdk import WorkspaceClient

        return WorkspaceClient(
            host=os.environ["DATABRICKS_HOST"],
            token=os.environ["DATABRICKS_TOKEN"],
        )
    except ImportError:
        raise SystemExit(
            "databricks-sdk not installed. Run: pip install databricks-sdk"
        )


def find_job(client, env: str) -> int:
    """Find the job ID for the daily analytics pipeline in the given env."""
    job_name = f"[{env.upper()}] {JOB_NAME_PATTERN}"
    for job in client.jobs.list(name=job_name):
        logger.info(f"Found job: {job.settings.name} (id={job.job_id})")
        return job.job_id
    raise SystemExit(
        f"Job '{job_name}' not found in Databricks. "
        f"Run deploy_databricks_jobs.py --env {env} first."
    )


def wait_for_run(client, run_id: int) -> str:
    """Poll until the run finishes. Returns 'SUCCESS' or raises on failure."""
    elapsed = 0
    while elapsed < TIMEOUT:
        run = client.jobs.get_run(run_id=run_id)
        state = run.state
        life_cycle = (
            state.life_cycle_state.value if state.life_cycle_state else "UNKNOWN"
        )
        result = state.result_state.value if state.result_state else "-"
        logger.info(f"  run {run_id}: {life_cycle} / {result} ({elapsed}s elapsed)")

        if life_cycle in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR"):
            if result == "SUCCESS":
                return "SUCCESS"
            raise SystemExit(
                f"Databricks run {run_id} ended with {life_cycle}/{result}. "
                f"Check: {run.run_page_url}"
            )

        time.sleep(POLL_INTERVAL)
        elapsed += POLL_INTERVAL

    raise SystemExit(f"Timed out waiting for run {run_id} after {TIMEOUT}s")


@click.command()
@click.option("--env", type=click.Choice(["staging", "prod"]), required=True)
@click.option("--wait/--no-wait", default=True, help="Wait for run to complete")
@click.option("--job-name", default=None, help="Override job name pattern")
def main(env: str, wait: bool, job_name: str | None) -> None:
    global JOB_NAME_PATTERN
    if job_name:
        JOB_NAME_PATTERN = job_name

    client = get_client()
    job_id = find_job(client, env)

    logger.info(f"Triggering job {job_id} on {env}...")
    run = client.jobs.run_now(job_id=job_id)
    run_id = run.run_id
    logger.info(f"Run started: {run_id}")

    if not wait:
        logger.info("--no-wait set, exiting without waiting for completion")
        return

    logger.info(f"Waiting for run {run_id} to complete (timeout={TIMEOUT}s)...")
    result = wait_for_run(client, run_id)
    logger.info(f"Run {run_id} completed: {result}")


if __name__ == "__main__":
    main()
