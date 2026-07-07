"""Weekly Jira Ticket Report for the AI-SDLC project.

Queries Jira for:
  - Tickets completed in the last N days (Done)
  - Tickets created in the last N days
  - Tickets currently In Progress
  - Blocked tickets

Usage:
  python workflow/weekly_report.py
  python workflow/weekly_report.py --days 7 --output report.md
  python workflow/weekly_report.py --days 7 --publish-confluence
  python workflow/weekly_report.py --days 7 --output /tmp/report.md --publish-confluence
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import get, require  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402
from workflow.confluence_workflow import ConfluenceClient  # noqa: E402
from workflow.standup_report import StandupClient, _issue_row  # noqa: E402

logger = get_logger(__name__)
console = Console()

REPORT_PAGE_TITLE = "AI-SDLC Weekly Jira Report"
CONFLUENCE_SPACE = "OOP"


class WeeklyReportClient(StandupClient):
    """Extends StandupClient with tickets-created query."""

    def created_recently(self, days: int = 7) -> list:
        """Tickets created in the last N days."""
        jql = (
            f"project = {self.project} "
            f"AND created >= -{days}d "
            f"ORDER BY created DESC"
        )
        return self._search(jql, fields="summary,status,priority,assignee")


def _issue_row_with_status(issue: dict) -> tuple[str, str, str, str, str]:
    fields = issue["fields"]
    key = issue["key"]
    summary = fields.get("summary", "")[:70]
    status = (
        fields.get("status", {}).get("name", "—") if fields.get("status") else "—"
    )
    priority = (
        fields.get("priority", {}).get("name", "—") if fields.get("priority") else "—"
    )
    assignee = (
        fields.get("assignee", {}).get("displayName", "Unassigned")
        if fields.get("assignee")
        else "Unassigned"
    )
    return key, summary, status, priority, assignee


def build_report(
    days: int = 7, project: Optional[str] = None
) -> tuple[str, dict]:
    """Query Jira and return (plain_text_report, data_dict)."""
    client = WeeklyReportClient()
    if project:
        client.project = project

    today = date.today()
    start_date = (today - timedelta(days=days)).isoformat()
    run_date = today.isoformat()

    done = client.completed_recently(days=days)
    created = client.created_recently(days=days)
    wip = client.in_progress()
    blocked = client.blocked()

    data = {
        "completed": done,
        "created": created,
        "in_progress": wip,
        "blocked": blocked,
        "days": days,
        "project": client.project,
        "run_date": run_date,
        "start_date": start_date,
    }

    lines = [
        f"# AI-SDLC Weekly Jira Report",
        f"**Period:** {start_date} to {run_date} | **Project:** {client.project}",
        "",
        f"## Completed (last {days} days) — {len(done)} ticket(s)",
    ]
    if done:
        for issue in done:
            key, summary, _, _ = _issue_row(issue)
            lines.append(f"- [DONE] {key}: {summary}")
    else:
        lines.append("- None")
    lines.append("")

    lines.append(f"## Created This Period — {len(created)} ticket(s)")
    if created:
        for issue in created:
            key, summary, status, _, _ = _issue_row_with_status(issue)
            lines.append(f"- [NEW]  {key}: {summary}  ({status})")
    else:
        lines.append("- None")
    lines.append("")

    lines.append(f"## In Progress — {len(wip)} ticket(s)")
    if wip:
        for issue in wip:
            key, summary, priority, assignee = _issue_row(issue)
            lines.append(f"- [WIP]  {key}: {summary}  ({priority} / {assignee})")
    else:
        lines.append("- None")
    lines.append("")

    if blocked:
        lines.append(f"## Blocked — {len(blocked)} ticket(s)")
        for issue in blocked:
            key, summary, _, _ = _issue_row(issue)
            lines.append(f"- [!]    {key}: {summary}")
        lines.append("")

    return "\n".join(lines), data


def _build_confluence_html(data: dict) -> str:
    run_date = data["run_date"]
    start_date = data["start_date"]
    project = data["project"]
    days = data["days"]
    done = data["completed"]
    created = data["created"]
    wip = data["in_progress"]
    blocked = data["blocked"]
    jira_base = get("JIRA_BASE_URL", "https://your-org.atlassian.net").rstrip("/")

    def _link(key: str) -> str:
        return f'<a href="{jira_base}/browse/{key}">{key}</a>'

    def _rows(issues: list, include_status: bool = False) -> str:
        if not issues:
            cols = 5 if include_status else 4
            return f'<tr><td colspan="{cols}"><em>None</em></td></tr>'
        rows = []
        for issue in issues:
            key = issue["key"]
            fields = issue["fields"]
            summary = (fields.get("summary") or "")[:80]
            status = (
                fields.get("status", {}).get("name", "—")
                if fields.get("status")
                else "—"
            )
            priority = (
                fields.get("priority", {}).get("name", "—")
                if fields.get("priority")
                else "—"
            )
            assignee = (
                fields.get("assignee", {}).get("displayName", "Unassigned")
                if fields.get("assignee")
                else "Unassigned"
            )
            if include_status:
                rows.append(
                    f"<tr><td>{_link(key)}</td><td>{summary}</td>"
                    f"<td>{status}</td><td>{priority}</td><td>{assignee}</td></tr>"
                )
            else:
                rows.append(
                    f"<tr><td>{_link(key)}</td><td>{summary}</td>"
                    f"<td>{priority}</td><td>{assignee}</td></tr>"
                )
        return "\n        ".join(rows)

    if blocked:
        blocked_html = f"""
<ac:structured-macro ac:name="panel">
  <ac:parameter ac:name="borderColor">#FF5630</ac:parameter>
  <ac:parameter ac:name="bgColor">#FFEBE6</ac:parameter>
  <ac:body>
    <table>
      <tbody>
        <tr><th>Ticket</th><th>Summary</th><th>Priority</th><th>Assignee</th></tr>
        {_rows(blocked)}
      </tbody>
    </table>
  </ac:body>
</ac:structured-macro>"""
    else:
        blocked_html = "<p><em>No blocked tickets this period.</em></p>"

    dashboard_url = get("JIRA_DASHBOARD_URL", "")
    dashboard_link = (
        f'<p>&#128202; <a href="{dashboard_url}"><strong>View Live Jira Dashboard</strong></a></p>'
        if dashboard_url
        else ""
    )

    # Summary KPI table
    kpi_html = f"""
<table>
  <tbody>
    <tr>
      <th style="background:#E3FCEF;border:2px solid #36B37E;text-align:center;padding:10px">
        <p>&#9989; Completed</p>
        <p><strong>{len(done)}</strong> tickets</p>
      </th>
      <th style="background:#DEEBFF;border:2px solid #0052CC;text-align:center;padding:10px">
        <p>&#128195; Created</p>
        <p><strong>{len(created)}</strong> tickets</p>
      </th>
      <th style="background:#FFFAE6;border:2px solid #FF991F;text-align:center;padding:10px">
        <p>&#9203; In Progress</p>
        <p><strong>{len(wip)}</strong> tickets</p>
      </th>
      <th style="background:#FFEBE6;border:2px solid #FF5630;text-align:center;padding:10px">
        <p>&#128680; Blocked</p>
        <p><strong>{len(blocked)}</strong> tickets</p>
      </th>
    </tr>
  </tbody>
</table>"""

    return f"""
<ac:structured-macro ac:name="info">
  <ac:rich-text-body>
    <p>
      <strong>Weekly Report</strong> &nbsp;|&nbsp;
      Period: {start_date} to {run_date} &nbsp;|&nbsp;
      Project: {project} &nbsp;|&nbsp;
      Generated: {run_date}
    </p>
    {dashboard_link}
  </ac:rich-text-body>
</ac:structured-macro>

<h1>AI-SDLC Weekly Jira Report</h1>

<h2>&#128202; Summary</h2>
{kpi_html}

<h2>&#9989; Completed (last {days} days) &#8212; {len(done)} ticket(s)</h2>
<table>
  <thead>
    <tr><th>Ticket</th><th>Summary</th><th>Priority</th><th>Assignee</th></tr>
  </thead>
  <tbody>
    {_rows(done)}
  </tbody>
</table>

<h2>&#128195; Created This Period &#8212; {len(created)} ticket(s)</h2>
<table>
  <thead>
    <tr><th>Ticket</th><th>Summary</th><th>Status</th><th>Priority</th><th>Assignee</th></tr>
  </thead>
  <tbody>
    {_rows(created, include_status=True)}
  </tbody>
</table>

<h2>&#9203; In Progress &#8212; {len(wip)} ticket(s)</h2>
<table>
  <tbody>
    <tr><th>Ticket</th><th>Summary</th><th>Priority</th><th>Assignee</th></tr>
    {_rows(wip)}
  </tbody>
</table>

<h2>&#128680; Blocked &#8212; {len(blocked)} ticket(s)</h2>
{blocked_html}

<p><em>&#129302; Auto-generated by AI-SDLC weekly report on {run_date}.</em></p>
"""


def publish_confluence(data: dict, retries: int = 3) -> str:
    """Upsert the weekly report Confluence page. Returns the page webui URL."""
    space = get("CONFLUENCE_SPACE_KEY", CONFLUENCE_SPACE)
    html = _build_confluence_html(data)
    client = ConfluenceClient()
    for attempt in range(1, retries + 1):
        try:
            page = client.upsert_page(space, REPORT_PAGE_TITLE, html)
            url = page.get("_links", {}).get("webui", "")
            logger.info(f"Confluence page upserted: {url}")
            return url
        except Exception as e:
            if attempt == retries:
                raise
            logger.warning(f"Confluence update attempt {attempt} failed ({e}), retrying with fresh version...")
            import time
            time.sleep(2)
    return ""


def print_rich_report(days: int = 7, project: Optional[str] = None) -> None:
    """Print a rich-formatted weekly report to the terminal."""
    client = WeeklyReportClient()
    if project:
        client.project = project

    today = date.today()
    start_date = (today - timedelta(days=days)).isoformat()
    run_date = today.isoformat()

    done = client.completed_recently(days=days)
    created = client.created_recently(days=days)
    wip = client.in_progress()
    blocked = client.blocked()

    console.print(
        Panel(
            f"[bold]AI-SDLC Weekly Jira Report — {start_date} to {run_date}[/bold]",
            expand=False,
        )
    )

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
    console.print(
        f"\n[bold green]COMPLETED (last {days} days) — {len(done)} ticket(s)[/bold green]"
    )
    console.print(done_table)

    created_table = Table(show_header=True, header_style="bold blue")
    created_table.add_column("Ticket", style="cyan", width=12)
    created_table.add_column("Summary", width=55)
    created_table.add_column("Status")
    created_table.add_column("Assignee")
    if created:
        for issue in created:
            key, summary, status, _, assignee = _issue_row_with_status(issue)
            created_table.add_row(key, summary, status, assignee)
    else:
        created_table.add_row("—", "No new tickets this period", "—", "—")
    console.print(
        f"\n[bold blue]CREATED THIS PERIOD — {len(created)} ticket(s)[/bold blue]"
    )
    console.print(created_table)

    wip_table = Table(show_header=True, header_style="bold yellow")
    wip_table.add_column("Ticket", style="cyan", width=12)
    wip_table.add_column("Summary", width=55)
    wip_table.add_column("Priority")
    wip_table.add_column("Assignee")
    if wip:
        for issue in wip:
            key, summary, priority, assignee = _issue_row(issue)
            wip_table.add_row(key, summary, priority, assignee)
    else:
        wip_table.add_row("—", "Nothing in progress", "—", "—")
    console.print(f"\n[bold yellow]IN PROGRESS — {len(wip)} ticket(s)[/bold yellow]")
    console.print(wip_table)

    if blocked:
        blocked_table = Table(show_header=True, header_style="bold red")
        blocked_table.add_column("Ticket", style="cyan", width=12)
        blocked_table.add_column("Summary", width=60)
        for issue in blocked:
            key, summary, _, _ = _issue_row(issue)
            blocked_table.add_row(key, summary)
        console.print(
            f"\n[bold red]BLOCKED — {len(blocked)} ticket(s)[/bold red]"
        )
        console.print(blocked_table)


@click.command()
@click.option(
    "--days",
    default=7,
    show_default=True,
    help="Look-back window in days.",
)
@click.option(
    "--project",
    default=None,
    help="Jira project key (default: JIRA_PROJECT_KEY env var).",
)
@click.option(
    "--output",
    default=None,
    help="Write plain-text/markdown report to this file path.",
)
@click.option(
    "--publish-confluence",
    "to_confluence",
    is_flag=True,
    default=False,
    help="Upsert report to the AI-SDLC Weekly Jira Report Confluence page.",
)
def main(
    days: int,
    project: Optional[str],
    output: Optional[str],
    to_confluence: bool,
) -> None:
    """Generate weekly Jira ticket report."""
    if output or to_confluence:
        report_text, data = build_report(days=days, project=project)
        if output:
            with open(output, "w", encoding="utf-8") as f:
                f.write(report_text)
            click.echo(f"[OK] Weekly report written to {output}")
        if to_confluence:
            url = publish_confluence(data)
            click.echo(f"[OK] Confluence page updated: {url}")
    else:
        print_rich_report(days=days, project=project)


if __name__ == "__main__":
    main()
