"""Unit tests for insightops parsers (select_parser, log_parser, dag, upstream_filter)."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from insightops import log_parser  # noqa: E402
from insightops.dag import build_dag_from_manifest  # noqa: E402
from insightops.models import DbtFailure  # noqa: E402
from insightops.select_parser import output_columns, parse_projection  # noqa: E402
from insightops.upstream_filter import filter_root_causes  # noqa: E402

STG_ORDERS_SQL = """
with source as (
    select * from {{ source('raw_ecommerce', 'orders') }}
),

renamed as (
    select
        order_id,
        customer_id,
        lower(status)                                           as status,
        total_amount,
        coalesce(discount_amount, 0)                           as discount_amount,
        cast(created_at as timestamp_ntz)                      as created_at
    from source
)

select * from renamed
"""


class TestSelectParser:
    def test_parses_final_cte_projection(self):
        pairs = parse_projection(STG_ORDERS_SQL)
        aliases = [a for a, _ in pairs]
        assert aliases == [
            "order_id",
            "customer_id",
            "status",
            "total_amount",
            "discount_amount",
            "created_at",
        ]

    def test_bare_column_alias_is_column_name(self):
        pairs = dict(parse_projection(STG_ORDERS_SQL))
        assert pairs["order_id"] == "order_id"
        assert pairs["status"] == "lower(status)"

    def test_qualified_bare_column(self):
        sql = """
with joined as (
    select
        o.order_id,
        o.status,
        c.email
    from orders o
    left join customers c using (customer_id)
)

select * from joined
"""
        assert output_columns(sql) == ["order_id", "status", "email"]

    def test_function_args_do_not_split_projection(self):
        sql = """
with final as (
    select
        order_id,
        datediff('day', first_order, last_order) as tenure_days
    from x
)

select * from final
"""
        assert output_columns(sql) == ["order_id", "tenure_days"]


def _manifest_nodes():
    return {
        "model.analytics.stg_orders": {
            "name": "stg_orders",
            "original_file_path": "models/staging/stg_orders.sql",
            "depends_on": {"nodes": ["source.analytics.raw_ecommerce.orders"]},
        },
        "model.analytics.int_customer_orders": {
            "name": "int_customer_orders",
            "original_file_path": "models/intermediate/int_customer_orders.sql",
            "depends_on": {"nodes": ["model.analytics.stg_orders"]},
        },
        "model.analytics.fct_customer_lifetime_value": {
            "name": "fct_customer_lifetime_value",
            "original_file_path": "models/marts/fct_customer_lifetime_value.sql",
            "depends_on": {"nodes": ["model.analytics.int_customer_orders"]},
        },
    }


class TestDagAndUpstreamFilter:
    def test_downstream_transitive(self):
        dag = build_dag_from_manifest(_manifest_nodes())
        downstream = dag.all_downstream("model.analytics.stg_orders")
        assert downstream == {
            "model.analytics.int_customer_orders",
            "model.analytics.fct_customer_lifetime_value",
        }

    def test_filter_keeps_only_root_cause(self):
        """T7: 3 models fail, only stg_orders is the root cause."""
        dag = build_dag_from_manifest(_manifest_nodes())
        failures = [
            DbtFailure(uid, uid.split(".")[-1], "", "error", "boom", "model", [])
            for uid in _manifest_nodes()
        ]
        roots = filter_root_causes(failures, dag)
        assert [f.name for f in roots] == ["stg_orders"]

    def test_independent_failures_both_kept(self):
        """T8: two unrelated breakages both survive the filter."""
        nodes = _manifest_nodes()
        nodes["model.analytics.stg_products"] = {
            "name": "stg_products",
            "original_file_path": "models/staging/stg_products.sql",
            "depends_on": {"nodes": []},
        }
        dag = build_dag_from_manifest(nodes)
        failures = [
            DbtFailure("model.analytics.stg_orders", "stg_orders", "", "error", "x", "model", []),
            DbtFailure("model.analytics.stg_products", "stg_products", "", "error", "y", "model", []),
        ]
        assert len(filter_root_causes(failures, dag)) == 2


class TestLogParser:
    def test_parse_run_results(self, tmp_path):
        nodes = _manifest_nodes()
        run_results = {
            "results": [
                {"unique_id": "model.analytics.stg_orders", "status": "success", "message": None},
                {
                    "unique_id": "model.analytics.int_customer_orders",
                    "status": "error",
                    "message": "invalid identifier 'O.STATUS'",
                },
            ]
        }
        path = tmp_path / "run_results.json"
        path.write_text(json.dumps(run_results))
        failures = log_parser.parse_run_results(str(path), nodes)
        assert len(failures) == 1
        assert failures[0].name == "int_customer_orders"
        assert failures[0].path == "dbt/models/intermediate/int_customer_orders.sql"
        assert failures[0].depends_on == ["model.analytics.stg_orders"]

    def test_test_failure_attributed_to_model(self, tmp_path):
        nodes = _manifest_nodes()
        nodes["test.analytics.not_null_stg_orders_order_id"] = {
            "name": "not_null_stg_orders_order_id",
            "original_file_path": "models/staging/stg_staging.yml",
            "depends_on": {"nodes": ["model.analytics.stg_orders"]},
        }
        run_results = {
            "results": [
                {
                    "unique_id": "test.analytics.not_null_stg_orders_order_id",
                    "status": "fail",
                    "message": "Got 3 results",
                }
            ]
        }
        path = tmp_path / "run_results.json"
        path.write_text(json.dumps(run_results))
        failures = log_parser.parse_run_results(str(path), nodes)
        assert len(failures) == 1
        assert failures[0].name == "stg_orders"
        assert failures[0].resource_type == "test"
