"""Deploy / update Databricks job definitions from YAML configs.

Usage:
  python scripts/deploy_databricks_jobs.py --env staging
  python scripts/deploy_databricks_jobs.py --env prod --job daily_analytics_pipeline
  python scripts/deploy_databricks_jobs.py --validate-only
  python scripts/deploy_databricks_jobs.py --list --env staging
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click
import yaml

sys.path.insert(0, str(Path(__file__).parents[1]))
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

JOBS_DIR = Path(__file__).parents[1] / "databricks" / "jobs"


def load_job_configs() -> list[dict]:
    configs = []
    for path in sorted(JOBS_DIR.glob("*.yml")):
        with path.open() as f:
            config = yaml.safe_load(f)
            config["_source_file"] = str(path)
            configs.append(config)
    return configs


def get_api_headers() -> dict:
    token = os.environ.get("DATABRICKS_TOKEN", "")
    if not token:
        raise SystemExit("DATABRICKS_TOKEN environment variable not set")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def get_host() -> str:
    host = os.environ.get("DATABRICKS_HOST", "").rstrip("/")
    if not host:
        raise SystemExit("DATABRICKS_HOST environment variable not set")
    return host


def deploy_job(config: dict, env: str) -> None:
    import requests

    job_name = f"[{env.upper()}] {config['name']}"
    logger.info(f"Deploying job: {job_name}")

    host = get_host()
    headers = get_api_headers()
    job_settings = _build_job_settings(config, env)

    # Find existing job by name
    r = requests.get(
        f"{host}/api/2.1/jobs/list",
        headers=headers,
        params={"name": job_name},
    )
    r.raise_for_status()
    jobs = r.json().get("jobs", [])
    existing = jobs[0] if jobs else None

    if existing:
        job_id = existing["job_id"]
        r = requests.post(
            f"{host}/api/2.1/jobs/reset",
            headers=headers,
            json={"job_id": job_id, "new_settings": job_settings},
        )
        r.raise_for_status()
        logger.info(f"  Updated job {job_id}: {job_name}")
    else:
        r = requests.post(
            f"{host}/api/2.1/jobs/create",
            headers=headers,
            json=job_settings,
        )
        r.raise_for_status()
        job_id = r.json()["job_id"]
        logger.info(f"  Created job {job_id}: {job_name}")


def _build_job_settings(config: dict, env: str) -> dict:
    settings = dict(config)
    settings.pop("_source_file", None)
    settings["name"] = f"[{env.upper()}] {config['name']}"

    # Override notebook paths to point to the right environment repo
    for task in settings.get("tasks", []):
        nb = task.get("notebook_task", {})
        if nb.get("notebook_path"):
            nb["notebook_path"] = nb["notebook_path"].replace(
                "/Repos/ai-sdlc", f"/Repos/{env}/ai-sdlc"
            )
    return settings


@click.command()
@click.option("--env", type=click.Choice(["staging", "prod"]), default="staging")
@click.option("--job", default=None, help="Deploy a single named job")
@click.option("--validate-only", is_flag=True, help="Parse configs only, don't deploy")
@click.option("--list", "list_jobs", is_flag=True, help="List deployed jobs")
def main(env: str, job: str | None, validate_only: bool, list_jobs: bool):
    configs = load_job_configs()
    logger.info(f"Found {len(configs)} job config(s)")

    if validate_only:
        for c in configs:
            assert "name" in c, f"Missing 'name' in {c['_source_file']}"
            assert "tasks" in c, f"Missing 'tasks' in {c['_source_file']}"
        logger.info("✓ All job configs are valid")
        return

    if list_jobs:
        import requests

        r = requests.get(
            f"{get_host()}/api/2.1/jobs/list",
            headers=get_api_headers(),
        )
        r.raise_for_status()
        for j in r.json().get("jobs", []):
            if f"[{env.upper()}]" in j.get("settings", {}).get("name", ""):
                logger.info(f"  {j['job_id']}: {j['settings']['name']}")
        return

    to_deploy = [c for c in configs if job is None or c["name"] == job]
    if not to_deploy:
        raise SystemExit(f"No jobs found matching '{job}'")

    for config in to_deploy:
        deploy_job(config, env)

    logger.info(f"✓ Deployed {len(to_deploy)} job(s) to {env}")


if __name__ == "__main__":
    main()
