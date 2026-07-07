"""Slack notifications for the AI-SDLC / InsightOps workflow.

Usage:
  python workflow/slack_workflow.py alert --title "Pipeline failure" --text "..."
  python workflow/slack_workflow.py manual-review --model int_customer_orders \
      --reason "Pure column deletion"

Supports either an incoming webhook (SLACK_WEBHOOK_URL) or a bot token
(SLACK_BOT_TOKEN + SLACK_CHANNEL_ID via chat.postMessage).
"""

from __future__ import annotations

import os
import sys
import time
from typing import Optional

import click
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import get  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def _severity_style(severity: str, issue_count: int) -> tuple[str, str]:
    """(emoji, severity bar) for the report header, scaled by issue count."""
    if severity == "HIGH" and issue_count >= 5:
        return ":red_circle:", "🔴🔴🔴🔴🔴"
    if severity == "HIGH":
        return ":large_orange_circle:", "🟠🟠🟠🟠⬜"
    if issue_count >= 1:
        return ":large_yellow_circle:", "🟡🟡🟡⬜⬜"
    return ":large_green_circle:", "🟢🟢⬜⬜⬜"


class SlackClient:
    def __init__(self) -> None:
        self.webhook_url = get("SLACK_WEBHOOK_URL")
        self.bot_token = get("SLACK_BOT_TOKEN")
        self.channel_id = get("SLACK_CHANNEL_ID")
        if not self.webhook_url and not (self.bot_token and self.channel_id):
            raise EnvironmentError(
                "Set SLACK_WEBHOOK_URL, or SLACK_BOT_TOKEN + SLACK_CHANNEL_ID."
            )

    def post_blocks(self, blocks: list[dict], fallback_text: str) -> None:
        if self.webhook_url:
            resp = requests.post(
                self.webhook_url, json={"text": fallback_text, "blocks": blocks}
            )
            resp.raise_for_status()
        else:
            resp = requests.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {self.bot_token}"},
                json={
                    "channel": self.channel_id,
                    "text": fallback_text,
                    "blocks": blocks,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                raise RuntimeError(f"Slack API error: {data.get('error')}")
        logger.info(f"Slack message sent: {fallback_text[:80]}")

    def send_alert(
        self,
        run_id: str,
        severity: str,
        issues: list[dict],
        pr_url: Optional[str] = None,
        jira_key: Optional[str] = None,
        run_url: Optional[str] = None,
        narrative: Optional[str] = None,
    ) -> None:
        """Failure alert with per-issue root cause + links to the fix PR/Jira.

        Each issue dict: model, error_type, root_cause, fix, and optionally
        priority ("P1"/"P2") and file. ``narrative`` is an optional
        LLM-generated RCA summary appended as its own section.
        """
        emoji, bar = _severity_style(severity, len(issues))
        now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        blocks: list[dict] = [
            {"type": "divider"},
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        ":shield: *InsightOps RCA Report*\n"
                        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
                        f"{emoji}  *Overall Severity:*  `{severity}`   {bar}\n\n"
                        f":1234:  *Total Issues:*  `{len(issues)}`\n"
                        f":clock1:  *Analysis Time:*  `{now}`\n"
                        f":robot_face:  *Engine:*  InsightOps · DET + LLM\n"
                        f":mag:  *Run ID:*  `{run_id}`"
                    ),
                },
            },
            {"type": "divider"},
        ]
        for i, issue in enumerate(issues, 1):
            priority = issue.get("priority", "P1" if severity == "HIGH" else "P2")
            sla = "4 hours" if priority == "P1" else "1 day"
            title = (
                f":small_red_triangle:  *Issue {i} of {len(issues)}*   ·   "
                f"*{priority}*\n"
                f"▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔\n\n"
                f":pushpin:  *`{issue['model']}`* — {issue['error_type']}\n"
                f":stopwatch:  Fix within *{sla}*"
            )
            if issue.get("file"):
                title += f"\n:file_folder:  *Affected File:*  `{issue['file']}`"
            blocks.append(
                {"type": "section", "text": {"type": "mrkdwn", "text": title}}
            )
            blocks.append(
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f":mag:  *Root Cause:*\n{issue['root_cause']}",
                        },
                        {
                            "type": "mrkdwn",
                            "text": f":hammer_and_wrench:  *Fix:*\n{issue['fix']}",
                        },
                    ],
                }
            )
            blocks.append({"type": "divider"})
        if narrative:
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f":brain:  *RCA Summary*\n{narrative[:2800]}",
                    },
                }
            )
        links = []
        if pr_url:
            links.append(f"<{pr_url}|:wrench: Review Fix PR>")
        if jira_key:
            jira_base = get("JIRA_BASE_URL", "").rstrip("/")
            links.append(f"<{jira_base}/browse/{jira_key}|:ticket: {jira_key}>")
        if run_url:
            links.append(f"<{run_url}|:clipboard: View CI Run>")
        if links:
            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "  |  ".join(links)},
                }
            )
        self.post_blocks(blocks, f"dbt pipeline failure — run {run_id} ({severity})")

    def send_manual_review(
        self,
        model: str,
        reason: str,
        column: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> None:
        """Escalation message when a failure could not be auto-fixed."""
        lines = [f"*Model:* `{model}`"]
        if column:
            lines.append(f"*Column:* `{column}`")
        lines.append(f"*Reason:* {reason}")
        if run_id:
            lines.append(f"*Run ID:* {run_id}")
        lines.append(
            "*Action:* run `/pipeline-heal "
            + (run_id or "<run-id>")
            + "` in Claude Code, or fix manually."
        )
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": ":warning: Manual Review Required",
                },
            },
            {"type": "section", "text": {"type": "mrkdwn", "text": "\n".join(lines)}},
        ]
        self.post_blocks(blocks, f"Manual review required: {model} — {reason}")


# ── CLI ───────────────────────────────────────────────────────────────────────


@click.group()
def cli():
    pass


@cli.command("alert")
@click.option("--run-id", required=True)
@click.option("--severity", default="HIGH")
@click.option("--model", "models", multiple=True, help="Affected model (repeatable)")
@click.option("--text", default="", help="Root-cause text for all issues")
@click.option("--pr-url", default=None)
@click.option("--jira-key", default=None)
def cmd_alert(run_id, severity, models, text, pr_url, jira_key):
    """Send a pipeline failure alert."""
    issues = [
        {
            "model": m,
            "error_type": "failure",
            "root_cause": text or "see CI logs",
            "fix": "see PR",
        }
        for m in (models or ("unknown",))
    ]
    SlackClient().send_alert(run_id, severity, issues, pr_url=pr_url, jira_key=jira_key)
    click.echo("[OK] Slack alert sent")


@cli.command("manual-review")
@click.option("--model", required=True)
@click.option("--reason", required=True)
@click.option("--column", default=None)
@click.option("--run-id", default=None)
def cmd_manual_review(model, reason, column, run_id):
    """Send a manual-review escalation message."""
    SlackClient().send_manual_review(model, reason, column=column, run_id=run_id)
    click.echo("[OK] Manual review message sent")


if __name__ == "__main__":
    cli()
