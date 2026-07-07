"""Unit tests for dedup store, PR builder, and Slack/Jira integration surfaces."""

import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from insightops.dedup_store import SeenErrorsStore, fingerprint  # noqa: E402
from insightops.models import DbtFailure, FixAttempt  # noqa: E402
from insightops.pr_builder import build_insightops_pr_body  # noqa: E402


def _failure(message="invalid identifier 'O.STATUS' at line 12"):
    return DbtFailure(
        unique_id="model.analytics.int_customer_orders",
        name="int_customer_orders",
        path="dbt/models/intermediate/int_customer_orders.sql",
        status="error",
        message=message,
        resource_type="model",
    )


class TestDedupStore:
    def test_fingerprint_stable_across_line_numbers(self):
        """T10: the same error at a different line is the same fingerprint."""
        a = _failure("invalid identifier 'O.STATUS' at line 12")
        b = _failure("invalid identifier 'O.STATUS' at line 47")
        assert fingerprint(a) == fingerprint(b)

    def test_different_models_differ(self):
        a = _failure()
        b = _failure()
        b.unique_id = "model.analytics.stg_orders"
        assert fingerprint(a) != fingerprint(b)

    def test_roundtrip_and_status(self, tmp_path):
        path = str(tmp_path / "seen.json")
        store = SeenErrorsStore(path)
        failure = _failure()
        assert not store.is_open(failure)
        store.mark_fixed(failure, "run-1", pr_number=42)
        store.save()

        reloaded = SeenErrorsStore(path)
        assert reloaded.is_open(failure)
        entry = reloaded.get(failure)
        assert entry["fix_pr_number"] == 42
        assert entry["first_seen_run_id"] == "run-1"

    def test_escalation_recorded(self, tmp_path):
        store = SeenErrorsStore(str(tmp_path / "seen.json"))
        failure = _failure()
        store.mark_escalated(failure, "run-2", reason="pure deletion")
        assert store.get(failure)["status"] == "escalated"


class TestPrBuilder:
    def _body(self):
        fix = FixAttempt(
            model_name="int_customer_orders",
            model_path="dbt/models/intermediate/int_customer_orders.sql",
            original_sql="a",
            fixed_sql="b",
            strategy="det-rename",
            description="Upstream stg_orders renamed status -> order_status.",
        )
        return build_insightops_pr_body(
            jira_id="SCRUM-99",
            run_id="12345",
            run_url="https://github.com/org/repo/actions/runs/12345",
            fixes=[fix],
            root_causes=[_failure()],
            escalated=[("fct_x", "pure deletion")],
            dbt_output="1 of 1 PASS int_customer_orders",
        )

    def test_body_satisfies_pr_body_check(self):
        """ci.yml pr-body-check requires SCRUM ref + <details> + dbt output."""
        body = self._body()
        assert "SCRUM-99" in body
        assert "<details>" in body
        assert "dbt" in body.lower()

    def test_body_lists_fixes_and_escalations(self):
        body = self._body()
        assert "det-rename" in body
        assert "fct_x" in body
        assert "pure deletion" in body


class TestSlackClient:
    def _client(self):
        with patch.dict(
            os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/T/B/X"}
        ):
            from workflow.slack_workflow import SlackClient

            return SlackClient()

    @patch("workflow.slack_workflow.requests.post")
    def test_send_alert_posts_blocks(self, mock_post):
        mock_post.return_value = MagicMock(status_code=200)
        client = self._client()
        client.send_alert(
            "12345",
            "HIGH",
            [{"model": "stg_orders", "error_type": "error", "root_cause": "rename", "fix": "PR"}],
            pr_url="https://github.com/org/repo/pull/1",
        )
        payload = mock_post.call_args.kwargs["json"]
        assert any("stg_orders" in str(block) for block in payload["blocks"])
        assert "12345" in payload["text"]

    @patch("workflow.slack_workflow.requests.post")
    def test_send_manual_review(self, mock_post):
        mock_post.return_value = MagicMock(status_code=200)
        client = self._client()
        client.send_manual_review("int_customer_orders", "pure deletion", run_id="99")
        payload = mock_post.call_args.kwargs["json"]
        assert "Manual review required" in payload["text"]


class TestJiraCreateIssue:
    @patch("workflow.jira_workflow.requests.post")
    def test_create_issue_returns_key(self, mock_post):
        mock_post.return_value = MagicMock(
            status_code=201,
            text='{"key": "SCRUM-101"}',
            json=lambda: {"key": "SCRUM-101"},
        )
        with patch.dict(
            os.environ,
            {
                "JIRA_BASE_URL": "https://example.atlassian.net",
                "JIRA_EMAIL": "a@b.c",
                "JIRA_API_TOKEN": "token",
            },
        ):
            from workflow.jira_workflow import JiraClient

            key = JiraClient().create_issue(
                summary="[InsightOps] test",
                description="desc",
                priority="P1",
                labels=["insightops"],
                due_date="2026-07-08",
            )
        assert key == "SCRUM-101"
        fields = mock_post.call_args.kwargs["json"]["fields"]
        assert fields["issuetype"]["name"] == "Bug"
        assert fields["labels"] == ["insightops"]
        assert fields["duedate"] == "2026-07-08"
