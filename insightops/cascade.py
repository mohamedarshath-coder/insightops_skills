"""Cascade fix: propagate a root-cause model's output-column renames downstream.

Only fires when the fixed model's own output columns changed (not for
input-only/ref-only fixes). Walks the transitive downstream DAG and applies
the same rename to every consumer that references the old column.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.dag import Dag  # noqa: E402
from insightops.det_engine import apply_rename  # noqa: E402
from insightops.models import FixAttempt, RenameFix  # noqa: E402
from insightops.select_parser import output_columns  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def _output_renames(fix: RenameFix) -> dict[str, str]:
    """Map of old -> new output column names between original and fixed SQL."""
    old_cols = output_columns(fix.original_sql)
    new_cols = output_columns(fix.fixed_sql)
    if old_cols == new_cols or len(old_cols) != len(new_cols):
        return {}
    return {o: n for o, n in zip(old_cols, new_cols) if o != n}


def propagate_output_changes(
    fix: RenameFix,
    fixed_unique_id: str,
    dag: Dag,
    nodes: dict,
    repo_root: str = ".",
    pending_fixes: dict[str, str] | None = None,
) -> list[FixAttempt]:
    """Patch downstream consumers of a model whose output columns changed.

    ``pending_fixes`` maps model paths to already-fixed SQL from earlier steps
    this run, so cascades stack instead of clobbering each other.
    """
    renames = _output_renames(fix)
    if not renames:
        return []

    pending_fixes = pending_fixes or {}
    attempts: list[FixAttempt] = []
    for consumer_id in dag.all_downstream(fixed_unique_id):
        node = nodes.get(consumer_id, {})
        path = node.get("original_file_path", "")
        if path and not path.startswith("dbt/"):
            path = f"dbt/{path}"
        if not path:
            continue

        if path in pending_fixes:
            sql = pending_fixes[path]
        else:
            try:
                with open(os.path.join(repo_root, path), "r", encoding="utf-8") as f:
                    sql = f.read()
            except OSError:
                continue

        patched = sql
        applied: list[str] = []
        for old_col, new_col in renames.items():
            if old_col in patched.lower():
                patched = apply_rename(patched, old_col, new_col)
                applied.append(f"{old_col} -> {new_col}")

        if patched != sql:
            name = dag.name_of(consumer_id)
            logger.info(f"Cascade: patching {name} ({', '.join(applied)})")
            attempts.append(
                FixAttempt(
                    model_name=name,
                    model_path=path,
                    original_sql=sql,
                    fixed_sql=patched,
                    strategy="cascade",
                    description=(
                        f"Cascade from {fix.model_name}: {', '.join(applied)}"
                    ),
                )
            )
    return attempts
