"""Filter a set of dbt failures down to true root-cause models.

If stg_orders is broken and int_customer_orders depends on it, the
intermediate model fails only because its upstream did — fixing it directly
would be wrong. Keep only failures with no broken upstream (transitively).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.dag import Dag  # noqa: E402
from insightops.models import DbtFailure  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def filter_root_causes(failures: list[DbtFailure], dag: Dag) -> list[DbtFailure]:
    broken = {f.unique_id for f in failures}

    def has_broken_upstream(node: str, visited: set[str]) -> bool:
        for upstream in dag.upstream(node):
            if upstream in visited:
                continue
            visited.add(upstream)
            if upstream in broken or has_broken_upstream(upstream, visited):
                return True
        return False

    root_causes = [f for f in failures if not has_broken_upstream(f.unique_id, set())]
    skipped = [f.name for f in failures if f not in root_causes]
    if skipped:
        logger.info(
            f"UpstreamFilter: skipping {len(skipped)} downstream casualty model(s): "
            f"{', '.join(skipped)}"
        )
    return root_causes
