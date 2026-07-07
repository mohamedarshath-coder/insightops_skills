"""Parse the final SELECT projection of a dbt model into alias -> expression pairs.

This repo's models consistently end with a terminal CTE plus a trailing
``select * from <cte>`` (see stg_orders.sql, int_customer_orders.sql), so the
meaningful projection is the body of that final CTE.
"""

from __future__ import annotations

import re


def strip_noise(sql: str) -> str:
    """Remove Jinja config blocks and SQL comments."""
    sql = re.sub(r"\{\{\s*config\([^}]*\)\s*\}\}", "", sql, flags=re.DOTALL)
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.DOTALL)
    return sql


def _final_cte_name(sql: str) -> str | None:
    match = re.search(r"select\s+\*\s+from\s+(\w+)\s*$", sql.strip(), re.IGNORECASE)
    return match.group(1) if match else None


def _cte_body(sql: str, cte_name: str) -> str | None:
    """Extract the balanced-paren body of ``<cte_name> as ( ... )``."""
    pattern = re.compile(rf"\b{re.escape(cte_name)}\s+as\s*\(", re.IGNORECASE)
    match = pattern.search(sql)
    if not match:
        return None
    start = match.end()
    depth = 1
    for i in range(start, len(sql)):
        if sql[i] == "(":
            depth += 1
        elif sql[i] == ")":
            depth -= 1
            if depth == 0:
                return sql[start:i]
    return None


def _split_top_level_commas(projection: str) -> list[str]:
    items, depth, current = [], 0, []
    for char in projection:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char == "," and depth == 0:
            items.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    tail = "".join(current).strip()
    if tail:
        items.append(tail)
    return [item for item in items if item]


def _projection_text(select_body: str) -> str | None:
    """Text between the outer SELECT and its FROM, comma-split-safe."""
    match = re.match(r"\s*select\s+(distinct\s+)?", select_body, re.IGNORECASE)
    if not match:
        return None
    start = match.end()
    depth = 0
    lowered = select_body.lower()
    for i in range(start, len(select_body)):
        if select_body[i] == "(":
            depth += 1
        elif select_body[i] == ")":
            depth -= 1
        elif depth == 0 and lowered.startswith("from", i):
            before = select_body[i - 1] if i > 0 else " "
            after = select_body[i + 4] if i + 4 < len(select_body) else " "
            if not before.isalnum() and before != "_" and not after.isalnum():
                return select_body[start:i]
    return select_body[start:]


def parse_projection(sql: str) -> list[tuple[str, str]]:
    """Return [(alias, source_expression)] for the model's final projection.

    ``select * from <cte>`` models resolve to the named CTE's projection;
    otherwise the outermost SELECT is used. A bare ``qualifier.column`` item
    yields (column, qualifier.column).
    """
    sql = strip_noise(sql)
    cte = _final_cte_name(sql)
    body = _cte_body(sql, cte) if cte else sql
    if body is None:
        body = sql
    projection = _projection_text(body)
    if projection is None:
        return []

    pairs: list[tuple[str, str]] = []
    for item in _split_top_level_commas(projection):
        item = " ".join(item.split())
        alias_match = re.search(r"\s+as\s+(\w+)\s*$", item, re.IGNORECASE)
        if alias_match:
            alias = alias_match.group(1)
            expr = item[: alias_match.start()].strip()
        else:
            expr = item
            tail = item.split(".")[-1].strip()
            alias = tail if re.fullmatch(r"\w+", tail) else item
        pairs.append((alias.lower(), expr))
    return pairs


def output_columns(sql: str) -> list[str]:
    """Ordered output column names of the model's final projection."""
    return [alias for alias, _ in parse_projection(sql)]
