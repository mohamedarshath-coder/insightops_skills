"""Jira integration for the AI-SDLC workflow.

Usage:
  python workflow/jira_workflow.py get-ticket DATA-123
  python workflow/jira_workflow.py transition DATA-123 "In Progress"
  python workflow/jira_workflow.py comment DATA-123 "PR #42 merged"
  python workflow/jira_workflow.py list-tickets --status "To Do"
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from typing import Optional

import click
import requests
from requests.auth import HTTPBasicAuth
from rich.console import Console
from rich.table import Table

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import get, require  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)
console = Console()


@dataclass
class JiraTicket:
    key: str
    summary: str
    description: str
    status: str
    priority: str
    assignee: str
    labels: list[str]
    components: list[str]
    acceptance_criteria: str
    story_points: Optional[int]
    sprint: Optional[str]

    def __str__(self) -> str:
        return (
            f"\n{'='*60}\n"
            f"Ticket  : {self.key}\n"
            f"Summary : {self.summary}\n"
            f"Status  : {self.status}\n"
            f"Priority: {self.priority}\n"
            f"Assignee: {self.assignee}\n"
            f"Labels  : {', '.join(self.labels)}\n"
            f"Story Pts: {self.story_points}\n"
            f"\nDescription:\n{self.description}\n"
            f"\nAcceptance Criteria:\n{self.acceptance_criteria}\n"
            f"{'='*60}\n"
        )


class JiraClient:
    def __init__(self) -> None:
        self.base_url = require("JIRA_BASE_URL").rstrip("/")
        self.auth = HTTPBasicAuth(require("JIRA_EMAIL"), require("JIRA_API_TOKEN"))
        self.headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _get(self, path: str, params: dict = None) -> dict:
        resp = requests.get(
            f"{self.base_url}/rest/api/3{path}",
            auth=self.auth,
            headers=self.headers,
            params=params or {},
        )
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, data: dict) -> dict:
        resp = requests.post(
            f"{self.base_url}/rest/api/3{path}",
            auth=self.auth,
            headers=self.headers,
            json=data,
        )
        resp.raise_for_status()
        return resp.json() if resp.text else {}

    def get_ticket(self, ticket_id: str) -> JiraTicket:
        data = self._get(f"/issue/{ticket_id}")
        fields = data["fields"]

        description_text = ""
        if fields.get("description"):
            description_text = _extract_adf_text(fields["description"])

        acceptance_criteria = ""
        for field_name in [
            "customfield_10016",
            "customfield_10014",
            "customfield_10028",
        ]:
            if fields.get(field_name) and isinstance(fields[field_name], dict):
                acceptance_criteria = _extract_adf_text(fields[field_name])
                break

        return JiraTicket(
            key=data["key"],
            summary=fields.get("summary", ""),
            description=description_text,
            status=fields["status"]["name"],
            priority=fields.get("priority", {}).get("name", "Medium"),
            assignee=(
                fields.get("assignee", {}).get("displayName", "Unassigned")
                if fields.get("assignee")
                else "Unassigned"
            ),
            labels=fields.get("labels", []),
            components=[c["name"] for c in fields.get("components", [])],
            acceptance_criteria=acceptance_criteria,
            story_points=fields.get("story_points") or fields.get("customfield_10016"),
            sprint=None,
        )

    def transition_ticket(self, ticket_id: str, transition_name: str) -> None:
        transitions = self._get(f"/issue/{ticket_id}/transitions")
        matched = next(
            (
                t
                for t in transitions["transitions"]
                if t["name"].lower() == transition_name.lower()
            ),
            None,
        )
        if not matched:
            available = [t["name"] for t in transitions["transitions"]]
            raise ValueError(
                f"Transition '{transition_name}' not found. Available: {available}"
            )
        self._post(
            f"/issue/{ticket_id}/transitions", {"transition": {"id": matched["id"]}}
        )
        logger.info(f"Transitioned {ticket_id} -> {transition_name}")

    def add_comment(self, ticket_id: str, comment: str) -> None:
        self._post(
            f"/issue/{ticket_id}/comment",
            {
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": comment}],
                        }
                    ],
                }
            },
        )
        logger.info(f"Comment added to {ticket_id}")

    def create_issue(
        self,
        summary: str,
        description: str,
        project: str = None,
        issue_type: str = "Bug",
        priority: str = None,
        labels: list[str] = None,
        due_date: str = None,
    ) -> str:
        """Create a Jira issue and return its key (e.g. SCRUM-42)."""
        fields: dict = {
            "project": {"key": project or get("JIRA_PROJECT_KEY", "SCRUM")},
            "issuetype": {"name": issue_type},
            "summary": summary,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description}],
                    }
                ],
            },
        }
        if priority:
            fields["priority"] = {"name": priority}
        if labels:
            fields["labels"] = labels
        if due_date:
            fields["duedate"] = due_date
        data = self._post("/issue", {"fields": fields})
        key = data.get("key", "")
        logger.info(f"Created Jira issue {key}: {summary}")
        return key

    def list_tickets(self, status: str = None, project: str = None) -> list[JiraTicket]:
        project_key = project or get("JIRA_PROJECT_KEY", "SCRUM")
        jql = f"project = {project_key}"
        if status:
            jql += f' AND status = "{status}"'
        jql += " ORDER BY priority ASC"

        data = self._get("/search/jql", params={"jql": jql, "maxResults": 50})
        return [self.get_ticket(issue["key"]) for issue in data.get("issues", [])]


def _extract_adf_text(node: dict) -> str:
    """Recursively extract plain text from Atlassian Document Format."""
    if node.get("type") == "text":
        return node.get("text", "")
    parts = [_extract_adf_text(child) for child in node.get("content", [])]
    return "\n".join(filter(None, parts))


# ── CLI ───────────────────────────────────────────────────────────────────────


@click.group()
def cli():
    pass


@cli.command("get-ticket")
@click.argument("ticket_id")
def cmd_get_ticket(ticket_id: str):
    """Fetch and display a Jira ticket."""
    client = JiraClient()
    ticket = client.get_ticket(ticket_id)
    console.print(str(ticket))
    # Also output structured JSON for programmatic use
    print(
        json.dumps(
            {
                "key": ticket.key,
                "summary": ticket.summary,
                "description": ticket.description,
                "status": ticket.status,
                "labels": ticket.labels,
                "acceptance_criteria": ticket.acceptance_criteria,
            }
        )
    )


@cli.command("transition")
@click.argument("ticket_id")
@click.argument("transition_name")
def cmd_transition(ticket_id: str, transition_name: str):
    """Move a ticket to a new status."""
    JiraClient().transition_ticket(ticket_id, transition_name)
    click.echo(f"[OK] {ticket_id} -> {transition_name}")


@cli.command("comment")
@click.argument("ticket_id")
@click.argument("comment")
def cmd_comment(ticket_id: str, comment: str):
    """Add a comment to a Jira ticket."""
    JiraClient().add_comment(ticket_id, comment)
    click.echo(f"[OK] Comment added to {ticket_id}")


@cli.command("create-issue")
@click.option("--summary", required=True)
@click.option("--description", required=True)
@click.option("--project", default=None)
@click.option("--issue-type", default="Bug")
@click.option("--priority", default=None)
@click.option("--label", "labels", multiple=True)
@click.option("--due-date", default=None, help="YYYY-MM-DD")
def cmd_create_issue(summary, description, project, issue_type, priority, labels, due_date):
    """Create a Jira issue and print its key."""
    key = JiraClient().create_issue(
        summary=summary,
        description=description,
        project=project,
        issue_type=issue_type,
        priority=priority,
        labels=list(labels) or None,
        due_date=due_date,
    )
    click.echo(f"[OK] Created {key}")


@cli.command("list-tickets")
@click.option("--status", default=None, help="Filter by status")
@click.option("--project", default=None, help="Project key")
def cmd_list_tickets(status: Optional[str], project: Optional[str]):
    """List tickets from the project."""
    tickets = JiraClient().list_tickets(status=status, project=project)
    table = Table(title="Jira Tickets")
    table.add_column("Key", style="cyan")
    table.add_column("Summary")
    table.add_column("Status", style="yellow")
    table.add_column("Priority")
    for t in tickets:
        table.add_row(t.key, t.summary[:60], t.status, t.priority)
    console.print(table)


if __name__ == "__main__":
    cli()
