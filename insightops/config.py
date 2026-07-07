"""InsightOps configuration — thin wrapper over python.utils.config."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python.utils.config import get, require  # noqa: E402,F401

DEDUP_STORE_PATH = get("INSIGHTOPS_DEDUP_PATH", ".insightops/seen_errors.json")
TOGETHER_MODEL = get("TOGETHER_MODEL", "meta-llama/Llama-3.3-70B-Instruct-Turbo")
JIRA_PROJECT_KEY = get("JIRA_PROJECT_KEY", "SCRUM")


def together_api_key() -> str:
    return require("TOGETHER_API_KEY")
