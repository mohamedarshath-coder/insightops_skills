"""Failure-fingerprint dedup store backed by a git-tracked JSON file.

GitHub Actions runners are stateless; git is the durable store this repo
already uses for everything else. The updated file ships inside the fix PR
itself so state merges atomically with the fix. A second real-time layer
(checking for an already-open insightops-fix-* PR) lives in the orchestrator
and does not depend on this file being merged yet.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.models import DbtFailure  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

DEFAULT_PATH = ".insightops/seen_errors.json"


def fingerprint(failure: DbtFailure) -> str:
    normalized = re.sub(r"\d+", "N", failure.message.lower()).strip()
    raw = f"{failure.unique_id}|{normalized}|{failure.resource_type}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class SeenErrorsStore:
    def __init__(self, path: str = DEFAULT_PATH) -> None:
        self.path = path
        self.entries: dict[str, dict] = {}
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.entries = json.load(f)

    def get(self, failure: DbtFailure) -> Optional[dict]:
        return self.entries.get(fingerprint(failure))

    def is_open(self, failure: DbtFailure) -> bool:
        entry = self.get(failure)
        return bool(entry) and entry.get("status") in ("open", "escalated")

    def record(self, failure: DbtFailure, run_id: str, status: str, **extra) -> None:
        key = fingerprint(failure)
        entry = self.entries.get(
            key,
            {"model": failure.name, "first_seen_run_id": run_id},
        )
        entry.update({"last_seen_run_id": run_id, "status": status, **extra})
        self.entries[key] = entry

    def mark_fixed(self, failure: DbtFailure, run_id: str, pr_number: int) -> None:
        self.record(failure, run_id, "open", fix_pr_number=pr_number)

    def mark_escalated(
        self, failure: DbtFailure, run_id: str, reason: str = ""
    ) -> None:
        self.record(failure, run_id, "escalated", reason=reason)

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.entries, f, indent=2, sort_keys=True)
        logger.info(f"Dedup store saved: {self.path} ({len(self.entries)} entries)")
