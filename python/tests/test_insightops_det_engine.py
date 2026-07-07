"""Unit tests for the DET engine and cascade fix (T1-T6, T9 scenarios)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from insightops import det_engine  # noqa: E402
from insightops.cascade import propagate_output_changes  # noqa: E402
from insightops.dag import build_dag_from_manifest  # noqa: E402
from insightops.det_engine import apply_rename, detect_column_renames  # noqa: E402
from insightops.models import DbtFailure, RenameFix  # noqa: E402

OLD_STG = """
with renamed as (
    select
        order_id,
        lower(status) as status,
        total_amount
    from source
)

select * from renamed
"""

NEW_STG_RENAMED = """
with renamed as (
    select
        order_id,
        lower(status) as order_status,
        total_amount
    from source
)

select * from renamed
"""

NEW_STG_DELETED = """
with renamed as (
    select
        order_id,
        total_amount
    from source
)

select * from renamed
"""

DOWNSTREAM = """
with orders as (
    select * from {{ ref('stg_orders') }}
),

joined as (
    select
        o.order_id,
        o.status,
        case when o.status != 'cancelled' then o.total_amount else 0 end as net_revenue
    from orders o
)

select * from joined
"""


class TestRenameDetection:
    def test_single_rename_detected(self):
        """T1: status -> order_status is a 1:1 rename with a shared token."""
        diff = detect_column_renames(OLD_STG, NEW_STG_RENAMED)
        assert diff["renames"] == {"status": "order_status"}
        assert diff["deleted"] == []

    def test_pure_deletion_detected(self):
        """T2: dropped column with no rename pair lands in deleted."""
        diff = detect_column_renames(OLD_STG, NEW_STG_DELETED)
        assert diff["renames"] == {}
        assert diff["deleted"] == ["status"]

    def test_unrelated_names_not_paired(self):
        old = "with f as (select a, foo from x)\n\nselect * from f"
        new = "with f as (select a, bar from x)\n\nselect * from f"
        diff = detect_column_renames(old, new)
        assert diff["renames"] == {}
        assert diff["deleted"] == ["foo"]
        assert diff["added"] == ["bar"]


class TestApplyRename:
    def test_bare_projection_preserves_output_alias(self):
        """T5: o.status becomes o.order_status as status — contract kept."""
        fixed = apply_rename(DOWNSTREAM, "status", "order_status")
        assert "o.order_status as status," in fixed

    def test_case_expression_rewritten(self):
        """T3: occurrences inside case when are rewritten too."""
        fixed = apply_rename(DOWNSTREAM, "status", "order_status")
        assert "when o.order_status != 'cancelled'" in fixed

    def test_existing_alias_not_touched(self):
        sql = "select payment_type as payment_method from x"
        fixed = apply_rename(sql, "payment_type", "pay_type")
        assert "pay_type as payment_method" in fixed


def _setup_repo(tmp_path, upstream_sql, downstream_sql):
    staging = tmp_path / "dbt" / "models" / "staging"
    intermediate = tmp_path / "dbt" / "models" / "intermediate"
    staging.mkdir(parents=True)
    intermediate.mkdir(parents=True)
    (staging / "stg_orders.sql").write_text(upstream_sql)
    (intermediate / "int_customer_orders.sql").write_text(downstream_sql)
    return tmp_path


def _nodes():
    return {
        "model.analytics.stg_orders": {
            "name": "stg_orders",
            "original_file_path": "models/staging/stg_orders.sql",
            "depends_on": {"nodes": []},
        },
        "model.analytics.int_customer_orders": {
            "name": "int_customer_orders",
            "original_file_path": "models/intermediate/int_customer_orders.sql",
            "depends_on": {"nodes": ["model.analytics.stg_orders"]},
        },
    }


def _failure(message="invalid identifier 'O.STATUS'"):
    return DbtFailure(
        unique_id="model.analytics.int_customer_orders",
        name="int_customer_orders",
        path="dbt/models/intermediate/int_customer_orders.sql",
        status="error",
        message=message,
        resource_type="model",
        depends_on=["model.analytics.stg_orders"],
    )


class TestDetectRename:
    def test_end_to_end_rename_fix(self, tmp_path):
        """T1 end-to-end: upstream renamed, downstream patched."""
        repo = _setup_repo(tmp_path, NEW_STG_RENAMED, DOWNSTREAM)
        fix = det_engine.detect_rename(
            _failure(),
            build_dag_from_manifest(_nodes()),
            _nodes(),
            repo_root=str(repo),
            previous_version=lambda p: OLD_STG,
        )
        assert fix is not None
        assert fix.confidence == "fix"
        assert fix.old_column == "status"
        assert fix.new_column == "order_status"
        assert "o.order_status as status" in fix.fixed_sql

    def test_pure_deletion_escalates(self, tmp_path):
        """T2: deletion with no rename pair escalates, never guesses."""
        repo = _setup_repo(tmp_path, NEW_STG_DELETED, DOWNSTREAM)
        fix = det_engine.detect_rename(
            _failure(), build_dag_from_manifest(_nodes()), _nodes(),
            repo_root=str(repo), previous_version=lambda p: OLD_STG,
        )
        assert fix is not None
        assert fix.confidence == "escalate"
        assert "deletion" in fix.reason.lower()

    def test_cast_obscured_escalates(self, tmp_path):
        """T4: reference wrapped in cast() escalates."""
        downstream_cast = """
with orders as (
    select * from {{ ref('stg_orders') }}
),

joined as (
    select
        o.order_id,
        cast(o.status as varchar) as status_text
    from orders o
)

select * from joined
"""
        repo = _setup_repo(tmp_path, NEW_STG_RENAMED, downstream_cast)
        fix = det_engine.detect_rename(
            _failure(), build_dag_from_manifest(_nodes()), _nodes(),
            repo_root=str(repo), previous_version=lambda p: OLD_STG,
        )
        assert fix is not None
        assert fix.confidence == "escalate"
        assert "cast" in fix.reason.lower()

    def test_compilation_error_escalates_as_ref_issue(self, tmp_path):
        """T9: ref() typo is classified as compilation error, not a rename."""
        repo = _setup_repo(tmp_path, NEW_STG_RENAMED, DOWNSTREAM)
        failure = _failure("Compilation Error: depends on a node named 'stg_order' which was not found")
        fix = det_engine.detect_rename(
            failure, build_dag_from_manifest(_nodes()), _nodes(),
            repo_root=str(repo), previous_version=lambda p: OLD_STG,
        )
        assert fix is not None
        assert fix.confidence == "escalate"
        assert "compilation" in fix.reason.lower()


class TestCascade:
    def test_output_change_propagates_downstream(self, tmp_path):
        """T6: fixed model's output column rename patches its consumers."""
        nodes = _nodes()
        nodes["model.analytics.fct_ltv"] = {
            "name": "fct_ltv",
            "original_file_path": "models/marts/fct_ltv.sql",
            "depends_on": {"nodes": ["model.analytics.int_customer_orders"]},
        }
        marts = tmp_path / "dbt" / "models" / "marts"
        marts.mkdir(parents=True)
        consumer_sql = """
with base as (
    select * from {{ ref('int_customer_orders') }}
),

final as (
    select
        order_id,
        net_revenue
    from base
)

select * from final
"""
        (marts / "fct_ltv.sql").write_text(consumer_sql)

        # A fix whose OUTPUT column changed: net_revenue -> gross_revenue
        fix = RenameFix(
            model_name="int_customer_orders",
            model_path="dbt/models/intermediate/int_customer_orders.sql",
            old_column="x",
            new_column="y",
            upstream_model="stg_orders",
            confidence="fix",
            reason="",
            original_sql=DOWNSTREAM,
            fixed_sql=DOWNSTREAM.replace("as net_revenue", "as gross_revenue"),
        )
        attempts = propagate_output_changes(
            fix, "model.analytics.int_customer_orders",
            build_dag_from_manifest(nodes), nodes, repo_root=str(tmp_path),
        )
        assert len(attempts) == 1
        assert attempts[0].model_name == "fct_ltv"
        assert "gross_revenue as net_revenue" in attempts[0].fixed_sql

    def test_no_output_change_no_cascade(self):
        fix = RenameFix(
            model_name="int_customer_orders",
            model_path="p",
            old_column="status",
            new_column="order_status",
            upstream_model="stg_orders",
            confidence="fix",
            reason="",
            original_sql=DOWNSTREAM,
            fixed_sql=apply_rename(DOWNSTREAM, "status", "order_status"),
        )
        dag = build_dag_from_manifest(_nodes())
        attempts = propagate_output_changes(
            fix, "model.analytics.int_customer_orders", dag, _nodes()
        )
        assert attempts == []
