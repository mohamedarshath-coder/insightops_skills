"""Parse dbt artifacts (manifest.json / run_results.json) into failure objects."""

from __future__ import annotations

import json
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.models import DbtFailure  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

FAILED_STATUSES = {"error", "fail"}


def parse_manifest(path: str) -> dict:
    """Load manifest.json and return its nodes map (unique_id -> node dict)."""
    with open(path, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    return manifest.get("nodes", {})


def _model_depends_on(node: dict) -> list[str]:
    return [
        dep
        for dep in node.get("depends_on", {}).get("nodes", [])
        if dep.startswith("model.")
    ]


def _repo_path(node: dict) -> str:
    original = node.get("original_file_path", "")
    if not original:
        return ""
    # manifest paths are dbt-project-relative; models live under dbt/ in this repo
    return original if original.startswith("dbt/") else f"dbt/{original}"


def parse_run_results(
    path: str, nodes: dict, supplement_log: Optional[str] = None
) -> list[DbtFailure]:
    """Extract failed model/test nodes from run_results.json.

    Test failures are attributed to the model they test so downstream logic
    always operates on model nodes. ``supplement_log`` (raw CI log text) is
    appended to the failure message when run_results truncates the warehouse
    error.
    """
    with open(path, "r", encoding="utf-8") as f:
        run_results = json.load(f)

    failures: list[DbtFailure] = []
    for result in run_results.get("results", []):
        status = result.get("status", "")
        if status not in FAILED_STATUSES:
            continue

        unique_id = result.get("unique_id", "")
        node = nodes.get(unique_id, {})
        message = result.get("message") or ""

        # Attribute test failures to the tested model
        if unique_id.startswith("test."):
            tested = _model_depends_on(node)
            if tested:
                model_node = nodes.get(tested[0], {})
                failures.append(
                    DbtFailure(
                        unique_id=tested[0],
                        name=model_node.get("name", tested[0]),
                        path=_repo_path(model_node),
                        status=status,
                        message=f"dbt test {node.get('name', unique_id)} failed: {message}",
                        resource_type="test",
                        depends_on=_model_depends_on(model_node),
                    )
                )
            continue

        if supplement_log and unique_id.split(".")[-1] in supplement_log:
            snippet = _extract_log_snippet(supplement_log, unique_id.split(".")[-1])
            if snippet and snippet not in message:
                message = f"{message}\n{snippet}".strip()

        failures.append(
            DbtFailure(
                unique_id=unique_id,
                name=node.get("name", unique_id.split(".")[-1]),
                path=_repo_path(node),
                status=status,
                message=message,
                resource_type="model",
                depends_on=_model_depends_on(node),
            )
        )

    # Collapse duplicate failures for the same model (e.g. model error + test fail)
    deduped: dict[str, DbtFailure] = {}
    for failure in failures:
        existing = deduped.get(failure.unique_id)
        if existing is None or (
            existing.resource_type == "test" and failure.resource_type == "model"
        ):
            deduped[failure.unique_id] = failure

    result_list = list(deduped.values())
    logger.info(f"Parsed {len(result_list)} failed model(s) from {path}")
    return result_list


def _extract_log_snippet(log_text: str, model_name: str, context: int = 3) -> str:
    """Pull a few lines around the model's error from the raw CI log."""
    lines = log_text.splitlines()
    for i, line in enumerate(lines):
        if model_name in line and ("error" in line.lower() or "fail" in line.lower()):
            return "\n".join(lines[i : i + context])
    return ""
