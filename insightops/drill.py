"""Drill mode: synthesize a run_results.json for a fire-drill healing run.

When the warehouse is unavailable (or you just want to rehearse), the handler
workflow can be dispatched manually with a model name. This writes a minimal
run_results.json marking that model as failed — everything downstream of the
orchestrator (DET fix from real git history, PR, Jira, Slack) then runs for
real.

Usage:
  python -m insightops.drill --model int_customer_orders \
      --manifest dbt/target/manifest.json \
      --out dbt/target/run_results.json \
      [--message "SQL compilation error: invalid identifier 'O.STATUS'"]
"""

from __future__ import annotations

import json
import os
import sys

import click

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.log_parser import parse_manifest  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)


def synthesize_run_results(
    model_name: str, manifest_path: str, out_path: str, message: str = ""
) -> str:
    """Write a run_results.json with the given model marked as errored.

    Returns the model's unique_id. Raises ValueError if the model is not in
    the manifest.
    """
    nodes = parse_manifest(manifest_path)
    unique_id = next(
        (
            uid
            for uid, node in nodes.items()
            if uid.startswith("model.") and node.get("name") == model_name
        ),
        None,
    )
    if unique_id is None:
        raise ValueError(f"Model '{model_name}' not found in {manifest_path}")

    run_results = {
        "metadata": {"generated_by": "insightops-drill"},
        "results": [
            {
                "unique_id": unique_id,
                "status": "error",
                "message": message
                or f"Drill: simulated failure in {model_name} "
                "(SQL compilation error: invalid identifier)",
            }
        ],
    }
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(run_results, f, indent=2)
    logger.info(f"Drill run_results written: {out_path} ({unique_id})")
    return unique_id


@click.command()
@click.option("--model", required=True, help="Model to mark as failed")
@click.option("--manifest", default="dbt/target/manifest.json")
@click.option("--out", default="dbt/target/run_results.json")
@click.option("--message", default="", help="Error message to embed")
def main(model: str, manifest: str, out: str, message: str):
    """Synthesize a failed run_results.json for a healing fire drill."""
    unique_id = synthesize_run_results(model, manifest, out, message)
    click.echo(f"[OK] {unique_id} marked as failed in {out}")


if __name__ == "__main__":
    main()
