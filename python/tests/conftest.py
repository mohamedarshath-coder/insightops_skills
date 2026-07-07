"""Pytest configuration and shared fixtures."""

import pytest


@pytest.fixture(autouse=True)
def mock_env_vars(request, monkeypatch):
    """Provide stub env vars so unit tests never need real credentials.
    Skipped for tests marked @pytest.mark.integration which use real credentials.
    """
    if request.node.get_closest_marker("integration"):
        return
    env = {
        "SNOWFLAKE_ACCOUNT": "test.account",
        "SNOWFLAKE_USER": "test_user",
        "SNOWFLAKE_PASSWORD": "test_password",
        "JIRA_BASE_URL": "https://test.atlassian.net",
        "JIRA_EMAIL": "test@test.com",
        "JIRA_API_TOKEN": "test_token",
        "CONFLUENCE_BASE_URL": "https://test.atlassian.net/wiki",
        "CONFLUENCE_EMAIL": "test@test.com",
        "CONFLUENCE_API_TOKEN": "test_token",
        "GITHUB_TOKEN": "test_ghp",
        "GITHUB_REPO": "test-org/ai-sdlc",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
