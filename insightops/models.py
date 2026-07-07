"""Shared dataclasses for the InsightOps self-healing pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DbtFailure:
    """A single failed dbt node extracted from run_results.json."""

    unique_id: str  # e.g. model.analytics.int_customer_orders
    name: str  # e.g. int_customer_orders
    path: str  # repo-relative SQL path, e.g. dbt/models/intermediate/int_customer_orders.sql
    status: str  # "error" (model) or "fail" (test)
    message: str
    resource_type: str  # "model" | "test"
    depends_on: list[str] = field(default_factory=list)  # upstream model unique_ids

    @property
    def is_compilation_error(self) -> bool:
        """dbt Jinja compilation error (e.g. ref() typo) — NOT Snowflake's
        runtime "SQL compilation error: invalid identifier", which is a
        column-level failure the DET engine should handle."""
        msg = self.message.lower()
        if "depends on a node named" in msg:
            return True
        return "compilation error" in msg and "invalid identifier" not in msg


@dataclass
class RenameFix:
    """A deterministic column-rename fix produced by the DET engine."""

    model_name: str  # broken (downstream) model
    model_path: str
    old_column: str
    new_column: str
    upstream_model: str  # model whose projection changed
    confidence: str  # "fix" | "escalate"
    reason: str
    original_sql: str = ""
    fixed_sql: str = ""
    strategy: str = "det-rename"

    @property
    def output_columns_changed(self) -> bool:
        from insightops.select_parser import output_columns

        if not self.original_sql or not self.fixed_sql:
            return False
        return output_columns(self.original_sql) != output_columns(self.fixed_sql)


@dataclass
class FixAttempt:
    """Any concrete file change proposed for the fix PR."""

    model_name: str
    model_path: str
    original_sql: str
    fixed_sql: str
    strategy: str  # "det-rename" | "cascade" | "llm"
    description: str
    source_failure: Optional[DbtFailure] = None


@dataclass
class ValidationResult:
    fix: FixAttempt
    passed: bool
    detail: str = ""


@dataclass
class FixResult:
    """Outcome of an LLM fix attempt."""

    fixed_sql: str
    confidence: str  # "fix" | "escalate"
    rationale: str
