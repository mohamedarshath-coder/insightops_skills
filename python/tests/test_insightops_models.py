"""Unit tests for insightops.models failure classification."""

import os
import sys

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from insightops.models import DbtFailure  # noqa: E402


def _failure(message):
    return DbtFailure(
        unique_id="model.analytics.m",
        name="m",
        path="dbt/models/m.sql",
        status="error",
        message=message,
        resource_type="model",
    )


class TestIsCompilationError:
    def test_ref_typo_is_compilation_error(self):
        msg = "Compilation Error in model x: depends on a node named 'stg_order' which was not found"
        assert _failure(msg).is_compilation_error

    def test_snowflake_invalid_identifier_is_not(self):
        """Snowflake's runtime 'SQL compilation error: invalid identifier'
        must route to the DET engine, not the ref-typo escalation."""
        msg = "000904 (42000): SQL compilation error: invalid identifier 'O.STATUS'"
        assert not _failure(msg).is_compilation_error

    def test_generic_dbt_compilation_error(self):
        assert _failure("Compilation Error: unexpected end of template").is_compilation_error
