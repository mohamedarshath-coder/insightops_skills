"""Lightweight dbt DAG built from manifest.json depends_on edges."""

from __future__ import annotations


class Dag:
    def __init__(self, upstreams: dict[str, set[str]]) -> None:
        self.upstreams = upstreams
        self.downstreams: dict[str, set[str]] = {node: set() for node in upstreams}
        for node, deps in upstreams.items():
            for dep in deps:
                self.downstreams.setdefault(dep, set()).add(node)

    def upstream(self, node: str) -> set[str]:
        return self.upstreams.get(node, set())

    def downstream(self, node: str) -> set[str]:
        return self.downstreams.get(node, set())

    def all_downstream(self, node: str) -> set[str]:
        """Transitive closure of downstream consumers."""
        seen: set[str] = set()
        stack = list(self.downstream(node))
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(self.downstream(current))
        return seen

    def name_of(self, unique_id: str) -> str:
        return unique_id.split(".")[-1]


def build_dag_from_manifest(nodes: dict) -> Dag:
    """Build the model-only DAG from a manifest nodes map."""
    upstreams: dict[str, set[str]] = {}
    for unique_id, node in nodes.items():
        if not unique_id.startswith("model."):
            continue
        upstreams[unique_id] = {
            dep
            for dep in node.get("depends_on", {}).get("nodes", [])
            if dep.startswith("model.")
        }
    return Dag(upstreams)
