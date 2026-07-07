"""DET engine: deterministic column-rename detection and fix via git history.

Diffs the upstream model's previous version (git HEAD~1) against its current
version to find renamed output columns, then rewrites references in the broken
downstream model — preserving the downstream model's own output aliases.
Ambiguous cases (pure deletions, expression-obscured renames) escalate rather
than guess.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.dag import Dag  # noqa: E402
from insightops.models import DbtFailure, RenameFix  # noqa: E402
from insightops.select_parser import output_columns, strip_noise  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

# Minimum snake_case tokens two column names must share to count as a rename
# (status -> order_status shares "status"; unrelated names share nothing).
MIN_SHARED_TOKENS = 1


def git_previous_version(path: str, repo_root: str = ".") -> Optional[str]:
    """Contents of a file at HEAD~1, or None if it didn't exist / no history."""
    rel_path = path.replace("\\", "/")
    result = subprocess.run(
        ["git", "show", f"HEAD~1:{rel_path}"],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    return result.stdout if result.returncode == 0 else None


def _shared_tokens(a: str, b: str) -> int:
    return len(set(a.lower().split("_")) & set(b.lower().split("_")))


def detect_column_renames(old_sql: str, new_sql: str) -> dict:
    """Compare two versions of a model's projection.

    Returns {"renames": {old: new}, "deleted": [cols], "added": [cols]} where
    renames are 1:1 pairings by shared-token overlap and everything unpaired
    lands in deleted/added.
    """
    old_cols = output_columns(old_sql)
    new_cols = output_columns(new_sql)
    removed = [c for c in old_cols if c not in new_cols]
    added = [c for c in new_cols if c not in old_cols]

    renames: dict[str, str] = {}
    remaining_added = list(added)
    for old_col in list(removed):
        best, best_score = None, 0
        for new_col in remaining_added:
            score = _shared_tokens(old_col, new_col)
            if score > best_score:
                best, best_score = new_col, score
        if best and best_score >= MIN_SHARED_TOKENS:
            renames[old_col] = best
            remaining_added.remove(best)

    deleted = [c for c in removed if c not in renames]
    return {"renames": renames, "deleted": deleted, "added": remaining_added}


def _column_is_referenced(sql: str, column: str) -> bool:
    return (
        re.search(rf"\b{re.escape(column)}\b", strip_noise(sql), re.IGNORECASE)
        is not None
    )


def _reference_is_cast_obscured(sql: str, column: str) -> bool:
    """True if every reference to the column sits inside a cast(...) call."""
    clean = strip_noise(sql)
    refs = [
        m.start()
        for m in re.finditer(rf"\b{re.escape(column)}\b", clean, re.IGNORECASE)
    ]
    if not refs:
        return False
    return all("cast" in clean[max(0, pos - 60) : pos].lower() for pos in refs)


def apply_rename(sql: str, old: str, new: str) -> str:
    """Rewrite references to a renamed upstream column, preserving output aliases.

    Bare projection items (``o.status,`` / ``status,``) become
    ``o.order_status as status`` so this model's own output contract is
    unchanged; every other occurrence (case expressions, join conditions)
    is a plain word-boundary replacement. Existing ``as`` aliases are kept.
    """
    lines = sql.splitlines(keepends=True)
    rewritten: list[str] = []
    bare_projection = re.compile(
        rf"^(\s*)((?:\w+\.)?){re.escape(old)}(\s*)(,?)(\s*)$", re.IGNORECASE
    )
    for line in lines:
        newline = "\n" if line.endswith("\n") else ""
        stripped = line.rstrip("\n")
        match = bare_projection.match(stripped)
        if match:
            indent, qualifier, _, comma, _ = match.groups()
            rewritten.append(f"{indent}{qualifier}{new} as {old}{comma}{newline}")
        else:
            rewritten.append(line)
    sql = "".join(rewritten)
    # Replace remaining references, but never the alias we just preserved
    return re.sub(
        rf"(?<![Aa][Ss] )\b{re.escape(old)}\b",
        new,
        sql,
    )


def detect_rename(
    failure: DbtFailure,
    dag: Dag,
    nodes: dict,
    repo_root: str = ".",
    previous_version: Callable[[str], Optional[str]] = None,
) -> Optional[RenameFix]:
    """Try to produce a deterministic rename fix for a broken model.

    Returns a RenameFix with confidence "fix" when a confident 1:1 rename in
    an upstream model explains the failure, confidence "escalate" when the
    situation is recognized but not safely auto-fixable (pure deletion,
    cast-obscured, ref typo), or None when no upstream change is found at all.
    """
    if previous_version is None:
        previous_version = lambda p: git_previous_version(p, repo_root)  # noqa: E731

    if failure.is_compilation_error:
        return RenameFix(
            model_name=failure.name,
            model_path=failure.path,
            old_column="",
            new_column="",
            upstream_model="",
            confidence="escalate",
            reason="Compilation error (likely a ref()/source() typo) — not a column rename.",
        )

    broken_path = os.path.join(repo_root, failure.path)
    try:
        with open(broken_path, "r", encoding="utf-8") as f:
            broken_sql = f.read()
    except OSError as exc:
        logger.warning(f"Cannot read {failure.path}: {exc}")
        return None

    for upstream_id in failure.depends_on:
        upstream_node = nodes.get(upstream_id, {})
        upstream_path = upstream_node.get("original_file_path", "")
        if upstream_path and not upstream_path.startswith("dbt/"):
            upstream_path = f"dbt/{upstream_path}"
        if not upstream_path:
            continue

        old_sql = previous_version(upstream_path)
        if old_sql is None:
            continue
        try:
            with open(
                os.path.join(repo_root, upstream_path), "r", encoding="utf-8"
            ) as f:
                new_sql = f.read()
        except OSError:
            continue

        diff = detect_column_renames(old_sql, new_sql)
        upstream_name = dag.name_of(upstream_id)

        for old_col, new_col in diff["renames"].items():
            if not _column_is_referenced(broken_sql, old_col):
                continue
            if _reference_is_cast_obscured(broken_sql, old_col):
                return RenameFix(
                    model_name=failure.name,
                    model_path=failure.path,
                    old_column=old_col,
                    new_column=new_col,
                    upstream_model=upstream_name,
                    confidence="escalate",
                    reason=(
                        f"Rename {old_col} -> {new_col} detected in {upstream_name}, "
                        f"but the reference in {failure.name} is wrapped in a cast() — "
                        "escalating rather than guessing."
                    ),
                )
            fixed_sql = apply_rename(broken_sql, old_col, new_col)
            logger.info(
                f"DET: {upstream_name} renamed {old_col} -> {new_col}; "
                f"patching {failure.name}"
            )
            return RenameFix(
                model_name=failure.name,
                model_path=failure.path,
                old_column=old_col,
                new_column=new_col,
                upstream_model=upstream_name,
                confidence="fix",
                reason=f"Upstream {upstream_name} renamed {old_col} -> {new_col}.",
                original_sql=broken_sql,
                fixed_sql=fixed_sql,
            )

        for deleted_col in diff["deleted"]:
            if _column_is_referenced(broken_sql, deleted_col):
                return RenameFix(
                    model_name=failure.name,
                    model_path=failure.path,
                    old_column=deleted_col,
                    new_column="",
                    upstream_model=upstream_name,
                    confidence="escalate",
                    reason=(
                        f"Column {deleted_col} was deleted from {upstream_name} with no "
                        "rename pair — pure deletion cannot be auto-fixed."
                    ),
                )

    return None
