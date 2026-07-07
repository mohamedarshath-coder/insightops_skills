"""Daily Standup Report generator for the AI-SDLC project.

Queries Jira for:
  - Tickets completed in the last 7 days (Done)
  - Tickets currently In Progress
  - Sprint health summary by status

Usage:
  python workflow/standup_report.py
  python workflow/standup_report.py --days 3
  python workflow/standup_report.py --project SCRUM --output standup.md
"""

from __future__ import annotations

import os
import sys
from datetime import date
from typing import List, Optional

import click
import requests
from requests.auth import HTTPBasicAuth
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import get, require  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)
console = Console()


class StandupClient:
    def __init__(self) -> None:
        self.base_url = require("JIRA_BASE_URL").rstrip("/")
        self.auth = HTTPBasicAuth(require("JIRA_EMAIL"), require("JIRA_API_TOKEN"))
        self.headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        self.project = get("JIRA_PROJECT_KEY", "SCRUM")

    def _search(
        self,
        jql: str,
        fields: str = "summary,status,priority,assignee",
        max_results: int = 100,
    ) -> list:
        all_issues: list = []
        start_at = 0
        page_size = min(max_results, 50)
        while True:
            resp = requests.get(
                f"{self.base_url}/rest/api/3/search/jql",
                auth=self.auth,
                headers=self.headers,
                params={
                    "jql": jql,
                    "fields": fields,
                    "maxResults": page_size,
                    "startAt": start_at,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            issues = data.get("issues", [])
            all_issues.extend(issues)
            total = data.get("total", 0)
            start_at += len(issues)
            if start_at >= min(total, max_results) or not issues:
                break
        return all_issues

    def completed_recently(self, days: int = 7) -> list:
        """Tickets moved to Done within the last N days."""
        jql = (
            f"project = {self.project} "
            f"AND status = Done "
            f"AND status CHANGED TO Done AFTER -{days}d "
            f"ORDER BY updated DESC"
        )
        return self._search(jql)

    def in_progress(self) -> list:
        """Tickets currently In Progress."""
        jql = (
            f"project = {self.project} "
            f'AND status = "In Progress" '
            f"ORDER BY priority ASC"
        )
        return self._search(jql)

    def sprint_health(self) -> dict:
        """Count tickets by status across the whole project."""
        statuses = ["To Do", "In Progress", "In Review", "Done"]
        counts: dict[str, int] = {}
        for status in statuses:
            jql = f'project = {self.project} AND status = "{status}"'
            issues = self._search(jql, fields="summary")
            counts[status] = len(issues)
        return counts

    def blocked(self) -> list:
        """Tickets with 'blocked' label or flagged."""
        jql = (
            f"project = {self.project} "
            f"AND (labels = blocked OR flagged = Impediment) "
            f"AND status != Done "
            f"ORDER BY priority ASC"
        )
        try:
            return self._search(jql)
        except Exception:
            return []


def _issue_row(issue: dict) -> tuple[str, str, str, str]:
    fields = issue["fields"]
    key = issue["key"]
    summary = fields.get("summary", "")[:70]
    priority = (
        fields.get("priority", {}).get("name", "—") if fields.get("priority") else "—"
    )
    assignee = (
        fields.get("assignee", {}).get("displayName", "Unassigned")
        if fields.get("assignee")
        else "Unassigned"
    )
    return key, summary, priority, assignee


def build_report(days: int = 7, project: Optional[str] = None) -> str:
    """Build standup report string."""
    client = StandupClient()
    if project:
        client.project = project

    today = date.today().isoformat()
    lines: List[str] = [
        f"DAILY STANDUP REPORT — {today}",
        "",
    ]

    # Completed
    done = client.completed_recently(days=days)
    lines.append(f"COMPLETED (last {days} days) — {len(done)} ticket(s):")
    if done:
        for issue in done:
            key, summary, _, _ = _issue_row(issue)
            lines.append(f"  [DONE] {key}: {summary}")
    else:
        lines.append("  None")
    lines.append("")

    # In Progress
    wip = client.in_progress()
    lines.append(f"IN PROGRESS — {len(wip)} ticket(s):")
    if wip:
        for issue in wip:
            key, summary, priority, assignee = _issue_row(issue)
            lines.append(f"  [WIP]  {key}: {summary}  ({priority})")
    else:
        lines.append("  None")
    lines.append("")

    # Blocked
    blocked = client.blocked()
    if blocked:
        lines.append(f"BLOCKED — {len(blocked)} ticket(s):")
        for issue in blocked:
            key, summary, _, _ = _issue_row(issue)
            lines.append(f"  [!]    {key}: {summary}")
        lines.append("")

    # Sprint health
    health = client.sprint_health()
    lines.append("SPRINT HEALTH:")
    for status, count in health.items():
        lines.append(f"  {status:<15}: {count}")
    total_done = health.get("Done", 0)
    total_all = sum(health.values())
    pct = round(total_done / total_all * 100) if total_all else 0
    lines.append(f"  Completion     : {pct}% ({total_done}/{total_all})")

    return "\n".join(lines)


def print_rich_report(days: int = 7, project: Optional[str] = None) -> None:
    """Print a rich-formatted standup report to the terminal."""
    client = StandupClient()
    if project:
        client.project = project

    today = date.today().isoformat()

    # Completed
    done = client.completed_recently(days=days)
    done_table = Table(show_header=True, header_style="bold green")
    done_table.add_column("Ticket", style="cyan", width=12)
    done_table.add_column("Summary", width=60)
    done_table.add_column("Assignee")
    if done:
        for issue in done:
            key, summary, _, assignee = _issue_row(issue)
            done_table.add_row(key, summary, assignee)
    else:
        done_table.add_row("—", "Nothing completed in this window", "—")

    # In Progress
    wip = client.in_progress()
    wip_table = Table(show_header=True, header_style="bold yellow")
    wip_table.add_column("Ticket", style="cyan", width=12)
    wip_table.add_column("Summary", width=60)
    wip_table.add_column("Priority")
    wip_table.add_column("Assignee")
    if wip:
        for issue in wip:
            key, summary, priority, assignee = _issue_row(issue)
            wip_table.add_row(key, summary, priority, assignee)
    else:
        wip_table.add_row("—", "Nothing in progress", "—", "—")

    # Sprint health
    health = client.sprint_health()
    health_table = Table(show_header=False)
    health_table.add_column("Status", style="bold")
    health_table.add_column("Count", justify="right")
    for status, count in health.items():
        health_table.add_row(status, str(count))
    total_done = health.get("Done", 0)
    total_all = sum(health.values())
    pct = round(total_done / total_all * 100) if total_all else 0
    health_table.add_row("Completion", f"{pct}% ({total_done}/{total_all})")

    console.print(Panel(f"[bold]DAILY STANDUP — {today}[/bold]", expand=False))
    console.print(
        f"\n[bold green]COMPLETED (last {days} days) — {len(done)} ticket(s)[/bold green]"
    )
    console.print(done_table)
    console.print(f"\n[bold yellow]IN PROGRESS — {len(wip)} ticket(s)[/bold yellow]")
    console.print(wip_table)
    console.print("\n[bold]SPRINT HEALTH[/bold]")
    console.print(health_table)


@click.command()
@click.option(
    "--days",
    default=7,
    show_default=True,
    help="Look-back window for completed tickets.",
)
@click.option(
    "--project",
    default=None,
    help="Jira project key (default: JIRA_PROJECT_KEY env var).",
)
@click.option(
    "--output", default=None, help="Write plain-text report to this file path."
)
def main(days: int, project: Optional[str], output: Optional[str]) -> None:
    """Generate daily standup report from Jira."""
    if output:
        report = build_report(days=days, project=project)
        with open(output, "w", encoding="utf-8") as f:
            f.write(report)
        click.echo(f"[OK] Standup report written to {output}")
    else:
        print_rich_report(days=days, project=project)


if __name__ == "__main__":
    main()
