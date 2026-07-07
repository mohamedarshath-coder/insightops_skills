"""InsightOps orchestrator — CLI entrypoint for the self-healing pipeline.

Usage:
  python -m insightops.orchestrator --run-id 12345 \
      --manifest dbt/target/manifest.json \
      --run-results dbt/target/run_results.json \
      [--log-file failed_run.log] [--target ci] [--dry-run] [--no-llm]

Flow: parse artifacts -> dedup -> upstream filter -> DET engine -> LLM
fallback -> cascade -> post-scan validation -> PR + Jira + Slack.
Always exits 0 (unless --strict): a healer that fails its own CI run is worse
than no healer.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import traceback
from typing import Optional

import click

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops import cascade as cascade_mod  # noqa: E402
from insightops import det_engine, log_parser, upstream_filter  # noqa: E402
from insightops.config import DEDUP_STORE_PATH, JIRA_PROJECT_KEY  # noqa: E402
from insightops.dag import build_dag_from_manifest  # noqa: E402
from insightops.dedup_store import SeenErrorsStore  # noqa: E402
from insightops.models import DbtFailure, FixAttempt  # noqa: E402
from insightops.pr_builder import build_insightops_pr_body  # noqa: E402
from insightops.validators import post_scan_validate  # noqa: E402
from python.utils.config import get  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def _has_open_fix_pr(model_name: str) -> bool:
    """Real-time dedup layer: is there already an open insightops-fix-* PR
    touching this model? Fails open (returns False) if GitHub is unreachable."""
    try:
        from workflow.git_workflow import GitHubClient

        repo = GitHubClient().repo
        for pr in repo.get_pulls(state="open"):
            if pr.head.ref.startswith("insightops-fix-") and any(
                model_name in f.filename for f in pr.get_files()
            ):
                logger.info(f"Open fix PR #{pr.number} already covers {model_name}")
                return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Open-PR dedup check skipped: {exc}")
    return False


def _notify_manual_review(
    model: str, reason: str, run_id: str, column: str = ""
) -> None:
    try:
        from workflow.slack_workflow import SlackClient

        SlackClient().send_manual_review(
            model, reason, column=column or None, run_id=run_id
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Slack manual-review notification skipped: {exc}")


def _severity(failures: list[DbtFailure]) -> str:
    return "HIGH" if any(f.resource_type == "model" for f in failures) else "MEDIUM"


def _incident_log(
    run_id: str,
    severity: str,
    root_causes: list[DbtFailure],
    fixes: list[FixAttempt],
    escalated: list[tuple[str, str]],
    pr_url: str = "",
    jira_key: str = "",
) -> None:
    """One structured JSON line per incident — greppable from the decision-log
    artifact / step summary for dashboards, mirroring InsightOps' CloudWatch log."""
    import json

    logger.info(
        json.dumps(
            {
                "event": "incident",
                "run_id": run_id,
                "severity": severity,
                "models_affected": [f.name for f in root_causes],
                "fix_strategies": sorted({f.strategy for f in fixes}),
                "files_changed": len(fixes),
                "escalated": [m for m, _ in escalated],
                "pr": pr_url,
                "jira": jira_key,
            }
        )
    )


def _rca_narrative(failures: list[DbtFailure]) -> Optional[str]:
    """Optional LLM-written RCA summary; skipped when no Together AI key."""
    if not get("TOGETHER_API_KEY"):
        return None
    try:
        from insightops.together_client import TogetherClient

        return TogetherClient().generate_rca_summary(failures)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"RCA narrative skipped: {exc}")
        return None


def _git(args: list[str], repo_root: str) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git"] + args, capture_output=True, text=True, cwd=repo_root
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def _open_fix_pr(
    fixes: list[FixAttempt],
    root_causes: list[DbtFailure],
    escalated: list[tuple[str, str]],
    run_id: str,
    run_url: str,
    dbt_output: str,
    store: SeenErrorsStore,
    repo_root: str,
    base: str,
):
    from workflow.git_workflow import GitHubClient
    from workflow.jira_workflow import JiraClient

    severity = _severity(root_causes)
    priority = "P1" if severity == "HIGH" else "P2"
    due_hours = 4 if severity == "HIGH" else 24
    due_date = time.strftime("%Y-%m-%d", time.localtime(time.time() + due_hours * 3600))

    jira_key = ""
    description = (
        f"Run: {run_url}\n"
        f"Root causes: {', '.join(f.name for f in root_causes)}\n"
        f"Fixes: {', '.join(f'{x.model_path} ({x.strategy})' for x in fixes)}\n"
        f"Severity: {severity} ({priority})"
    )
    # Jira instances vary: some lack a "Bug" type or P1/P2 priorities or a
    # due-date field on the create screen — fall back progressively.
    attempts = [
        ("Bug", priority, due_date),
        ("Task", priority, due_date),
        ("Task", None, due_date),
        ("Task", None, None),
    ]
    for issue_type, prio, due in attempts:
        try:
            jira_key = JiraClient().create_issue(
                summary=f"[InsightOps] Pipeline failure auto-healed (run {run_id})",
                description=description,
                project=JIRA_PROJECT_KEY,
                issue_type=issue_type,
                priority=prio,
                labels=["insightops", "auto-generated"],
                due_date=due,
            )
            break
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                f"Jira issue creation failed (type={issue_type}, priority={prio}): {exc}"
            )

    branch = f"insightops-fix-{run_id}-{int(time.time())}"
    _git(["checkout", "-b", branch], repo_root)
    for fix in fixes:
        _git(["add", fix.model_path], repo_root)
    store.save()
    _git(["add", store.path], repo_root)
    commit_prefix = jira_key or "INSIGHTOPS"
    _git(
        [
            "commit",
            "-m",
            f"{commit_prefix}: auto-fix pipeline failure from run {run_id}",
        ],
        repo_root,
    )
    _git(["push", "-u", "origin", branch], repo_root)

    body = build_insightops_pr_body(
        jira_id=jira_key or "SCRUM-000",
        run_id=run_id,
        run_url=run_url,
        fixes=fixes,
        root_causes=root_causes,
        escalated=escalated,
        dbt_output=dbt_output,
    )
    pr = GitHubClient().create_pr(
        branch=branch,
        title=f"[{jira_key or 'INSIGHTOPS'}] Auto-fix: pipeline self-heal for run {run_id}",
        body=body,
        base=base,
    )
    return pr, jira_key, severity


@click.command()
@click.option("--run-id", required=True, help="Failed CI run id")
@click.option("--manifest", "manifest_path", default="dbt/target/manifest.json")
@click.option(
    "--run-results", "run_results_path", default="dbt/target/run_results.json"
)
@click.option("--log-file", default=None, help="Raw CI log text (supplementary)")
@click.option("--target", default="ci", help="dbt target for post-scan validation")
@click.option("--repo-root", default=".")
@click.option("--base", default="main", help="Base branch for the fix PR")
@click.option("--dry-run", is_flag=True, help="Analyze and report only — no writes")
@click.option("--no-llm", is_flag=True, help="Disable the Together AI fallback")
@click.option(
    "--skip-dbt-validation", is_flag=True, help="Parse-only validation (no warehouse)"
)
@click.option("--strict", is_flag=True, help="Exit non-zero on internal errors")
def main(
    run_id: str,
    manifest_path: str,
    run_results_path: str,
    log_file: Optional[str],
    target: str,
    repo_root: str,
    base: str,
    dry_run: bool,
    no_llm: bool,
    skip_dbt_validation: bool,
    strict: bool,
):
    """Run the self-healing pipeline against a failed dbt run's artifacts."""
    try:
        _run(
            run_id,
            manifest_path,
            run_results_path,
            log_file,
            target,
            repo_root,
            base,
            dry_run,
            no_llm,
            skip_dbt_validation,
        )
    except Exception:  # noqa: BLE001
        logger.error(f"InsightOps orchestrator crashed:\n{traceback.format_exc()}")
        if strict:
            sys.exit(1)
    sys.exit(0)


def _run(
    run_id,
    manifest_path,
    run_results_path,
    log_file,
    target,
    repo_root,
    base,
    dry_run,
    no_llm,
    skip_dbt_validation,
):
    supplement = None
    if log_file and os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8", errors="replace") as f:
            supplement = f.read()

    if not os.path.exists(run_results_path):
        # e.g. a Databricks-dispatched failure with no dbt artifacts — alert
        # the team; there is nothing structured to auto-fix without run results
        logger.warning(
            f"No run_results.json at {run_results_path} — sending manual-review "
            "alert instead of auto-fixing."
        )
        if not dry_run:
            _notify_manual_review(
                "unknown",
                "Pipeline failure reported without dbt run results "
                "(likely a Databricks job failure) — investigate the run directly.",
                run_id,
            )
        return

    nodes = log_parser.parse_manifest(manifest_path)
    dag = build_dag_from_manifest(nodes)
    failures = log_parser.parse_run_results(run_results_path, nodes, supplement)
    if not failures:
        logger.info("No failed models found — nothing to heal.")
        return

    store = SeenErrorsStore(os.path.join(repo_root, DEDUP_STORE_PATH))
    fresh = [f for f in failures if dry_run or not _has_open_fix_pr(f.name)]
    if not fresh:
        logger.info("All failures already covered by open fix PRs.")
        return

    root_causes = upstream_filter.filter_root_causes(fresh, dag)
    logger.info(f"Root causes: {', '.join(f.name for f in root_causes)}")

    fixes: list[FixAttempt] = []
    escalated: list[tuple[str, str]] = []
    pending: dict[str, str] = {}

    for failure in root_causes:
        rename_fix = det_engine.detect_rename(failure, dag, nodes, repo_root)

        if rename_fix and rename_fix.confidence == "fix":
            attempt = FixAttempt(
                model_name=rename_fix.model_name,
                model_path=os.path.join(repo_root, rename_fix.model_path),
                original_sql=rename_fix.original_sql,
                fixed_sql=rename_fix.fixed_sql,
                strategy="det-rename",
                description=rename_fix.reason,
                source_failure=failure,
            )
            fixes.append(attempt)
            pending[rename_fix.model_path] = rename_fix.fixed_sql
            fixes.extend(
                _localize(
                    cascade_mod.propagate_output_changes(
                        rename_fix, failure.unique_id, dag, nodes, repo_root, pending
                    ),
                    repo_root,
                )
            )
            continue

        reason = (
            rename_fix.reason
            if rename_fix
            else "No upstream change detected by DET engine."
        )
        llm_fix = None if no_llm else _try_llm(failure, rename_fix, nodes, repo_root)
        if llm_fix:
            fixes.append(llm_fix)
            continue

        logger.info(f"Escalating {failure.name}: {reason}")
        escalated.append((failure.name, reason))
        store.record(failure, run_id, "escalated", reason=reason)
        if not dry_run:
            _notify_manual_review(
                failure.name,
                reason,
                run_id,
                column=rename_fix.old_column if rename_fix else "",
            )

    if dry_run:
        _print_dry_run_report(root_causes, fixes, escalated)
        return

    if not fixes:
        logger.info("No auto-fixable failures this run.")
        _incident_log(run_id, _severity(root_causes), root_causes, [], escalated)
        store.save()
        return

    validated, reverted = post_scan_validate(
        fixes,
        target=target,
        dbt_dir=os.path.join(repo_root, "dbt"),
        skip_dbt=skip_dbt_validation,
        staging_schema=get("SNOWFLAKE_STAGING_SCHEMA", ""),
    )
    for result in reverted:
        escalated.append((result.fix.model_name, result.detail))
        if result.fix.source_failure:
            store.record(
                result.fix.source_failure, run_id, "escalated", reason=result.detail
            )
        _notify_manual_review(
            result.fix.model_name, f"Fix reverted: {result.detail}", run_id
        )

    if not validated:
        logger.info("All fixes failed post-scan validation — nothing to PR.")
        store.save()
        return

    for fix in validated:
        if fix.source_failure:
            store.record(fix.source_failure, run_id, "open")

    run_url = f"https://github.com/{get('GITHUB_REPO', '')}/actions/runs/{run_id}"
    pr, jira_key, severity = _open_fix_pr(
        validated, root_causes, escalated, run_id, run_url, "", store, repo_root, base
    )
    for fix in validated:
        if fix.source_failure:
            store.mark_fixed(fix.source_failure, run_id, pr.number)
    store.save()

    try:
        from workflow.slack_workflow import SlackClient

        issues = [
            {
                "model": f.name,
                "error_type": f.resource_type,
                "root_cause": (
                    f.message.splitlines()[0][:200] if f.message else "unknown"
                ),
                "fix": next(
                    (x.description for x in validated if x.model_name == f.name),
                    "see PR",
                ),
            }
            for f in root_causes
        ]
        SlackClient().send_alert(
            run_id,
            severity,
            issues,
            pr_url=pr.html_url,
            jira_key=jira_key or None,
            run_url=run_url,
            narrative=_rca_narrative(root_causes),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Slack alert skipped: {exc}")

    _incident_log(
        run_id,
        severity,
        root_causes,
        validated,
        escalated,
        pr_url=pr.html_url,
        jira_key=jira_key,
    )

    logger.info(f"Self-heal complete: PR #{pr.number}, Jira {jira_key or 'n/a'}")


def _try_llm(failure, rename_fix, nodes, repo_root) -> Optional[FixAttempt]:
    try:
        from insightops.together_client import TogetherClient

        model_path = os.path.join(repo_root, failure.path)
        with open(model_path, "r", encoding="utf-8") as f:
            model_sql = f.read()

        upstream_context = ""
        previous_upstream = ""
        if failure.depends_on:
            upstream_node = nodes.get(failure.depends_on[0], {})
            up_path = upstream_node.get("original_file_path", "")
            if up_path and not up_path.startswith("dbt/"):
                up_path = f"dbt/{up_path}"
            if up_path and os.path.exists(os.path.join(repo_root, up_path)):
                with open(os.path.join(repo_root, up_path), "r", encoding="utf-8") as f:
                    upstream_context = f.read()
                previous_upstream = (
                    det_engine.git_previous_version(up_path, repo_root) or ""
                )

        result = TogetherClient().fix_model(
            failure, model_sql, upstream_context, previous_upstream
        )
        if result and result.confidence == "fix":
            return FixAttempt(
                model_name=failure.name,
                model_path=model_path,
                original_sql=model_sql,
                fixed_sql=result.fixed_sql,
                strategy="llm",
                description=f"LLM fix: {result.rationale[:150]}",
                source_failure=failure,
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"LLM fallback failed for {failure.name}: {exc}")
    return None


def _localize(attempts: list[FixAttempt], repo_root: str) -> list[FixAttempt]:
    for attempt in attempts:
        attempt.model_path = os.path.join(repo_root, attempt.model_path)
    return attempts


def _print_dry_run_report(root_causes, fixes, escalated) -> None:
    click.echo("\n=== InsightOps dry run ===")
    click.echo(f"\nRoot causes ({len(root_causes)}):")
    for f in root_causes:
        click.echo(
            f"  - {f.name}: {(f.message.splitlines()[0][:120] if f.message else '')}"
        )
    click.echo(f"\nProposed fixes ({len(fixes)}):")
    for fix in fixes:
        click.echo(f"  - {fix.model_path} [{fix.strategy}] {fix.description}")
    click.echo(f"\nEscalations ({len(escalated)}):")
    for model, reason in escalated:
        click.echo(f"  - {model}: {reason}")
    click.echo("")


if __name__ == "__main__":
    main()
