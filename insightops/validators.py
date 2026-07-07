"""Post-scan validation: prove a fix with real dbt tests, not just compilation.

For each fixed model, run ``dbt test --select <model>+`` scoped to the changed
model and its immediate downstream. For staging (view) models, additionally
force eager evaluation with a live smoke query — Snowflake views are lazy, so
a broken view can "compile fine" and only error on SELECT.

Files whose fixes fail validation are reverted (whole-file, conservative) and
excluded from the PR.
"""

from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.models import FixAttempt, ValidationResult  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def _run_dbt(args: list[str], dbt_dir: str, target: str) -> subprocess.CompletedProcess:
    cmd = ["dbt"] + args + ["--target", target]
    logger.info(f"Running: {' '.join(cmd)} (cwd={dbt_dir})")
    return subprocess.run(cmd, capture_output=True, text=True, cwd=dbt_dir)


def _smoke_query_staging_view(model_name: str, schema: str) -> tuple[bool, str]:
    """Force eager evaluation of a view via a live one-row query."""
    from python.utils.snowflake_conn import execute_query

    try:
        execute_query(
            f"SELECT COUNT(*) AS n FROM {schema}.{model_name.upper()} LIMIT 1"
        )
        return True, "smoke query ok"
    except (
        Exception
    ) as exc:  # noqa: BLE001 — any warehouse error means the view is broken
        return False, f"smoke query failed: {exc}"


def post_scan_validate(
    fixes: list[FixAttempt],
    target: str = "ci",
    dbt_dir: str = "dbt",
    skip_dbt: bool = False,
    staging_schema: str = "",
) -> tuple[list[FixAttempt], list[ValidationResult]]:
    """Write fixes to disk, validate each, revert failures.

    Returns (validated_fixes, reverted_results). With ``skip_dbt`` (dry runs,
    no warehouse available) fixes are written and accepted after a parse-only
    check.
    """
    for fix in fixes:
        with open(fix.model_path, "w", encoding="utf-8") as f:
            f.write(fix.fixed_sql)

    if skip_dbt:
        parse = _run_dbt(["parse"], dbt_dir, target) if _dbt_available() else None
        if parse is not None and parse.returncode != 0:
            logger.warning("dbt parse failed after applying fixes — reverting all")
            reverted = []
            for fix in fixes:
                _revert(fix)
                reverted.append(ValidationResult(fix, False, "dbt parse failed"))
            return [], reverted
        return fixes, []

    models_selector = " ".join(f"{fix.model_name}+" for fix in fixes)
    run = _run_dbt(["run", "--select", models_selector], dbt_dir, target)
    test = _run_dbt(["test", "--select", models_selector], dbt_dir, target)

    validated: list[FixAttempt] = []
    reverted: list[ValidationResult] = []
    combined_output = f"{run.stdout}\n{test.stdout}"

    for fix in fixes:
        failed = _model_failed_in_output(combined_output, fix.model_name) or (
            run.returncode != 0 and fix.model_name in run.stdout
        )
        detail = ""
        if (
            not failed
            and staging_schema
            and "/staging/" in fix.model_path.replace("\\", "/")
        ):
            ok, detail = _smoke_query_staging_view(fix.model_name, staging_schema)
            failed = not ok
        if failed:
            _revert(fix)
            reverted.append(
                ValidationResult(fix, False, detail or "dbt run/test failed after fix")
            )
            logger.warning(
                f"Post-scan validation failed for {fix.model_name} — reverted"
            )
        else:
            validated.append(fix)

    return validated, reverted


def _model_failed_in_output(output: str, model_name: str) -> bool:
    for line in output.splitlines():
        lowered = line.lower()
        if model_name in lowered and ("error" in lowered or "fail" in lowered):
            return True
    return False


def _revert(fix: FixAttempt) -> None:
    with open(fix.model_path, "w", encoding="utf-8") as f:
        f.write(fix.original_sql)


def _dbt_available() -> bool:
    try:
        subprocess.run(["dbt", "--version"], capture_output=True)
        return True
    except (OSError, FileNotFoundError):
        return False
