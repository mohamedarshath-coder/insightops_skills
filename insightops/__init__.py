"""InsightOps-for-dbt: CI-native self-healing pipeline.

Detects dbt failures from CI artifacts (manifest.json / run_results.json),
identifies root-cause models, applies deterministic column-rename fixes
(DET engine) with an LLM fallback, validates with real dbt tests, and opens
a GitHub PR + Jira bug + Slack alert.
"""
