"""Together AI (LLaMA-3.3-70B) fallback for fixes the DET engine can't make.

Strict prompt rules (matching InsightOps): fix ONLY the reported error, never
touch upstream models, never reformat untouched lines. Low-confidence answers
escalate to manual review instead of shipping a guess.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Optional

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from insightops.config import TOGETHER_MODEL, together_api_key  # noqa: E402
from insightops.models import DbtFailure, FixResult  # noqa: E402
from python.utils.logger import get_logger  # noqa: E402

logger = get_logger(__name__)

API_URL = "https://api.together.xyz/v1/chat/completions"

SYSTEM_PROMPT = """You are an expert dbt/Snowflake SQL engineer fixing a single broken dbt model.

Rules — follow ALL of them:
1. Fix ONLY the exact reported error. Do not modify any other lines.
2. Never generate a fix that targets an upstream model — only the broken model shown.
3. Do not remove commas, formatting, aliases, or comments on untouched lines.
4. Preserve all Jinja ({{ ref() }}, {{ source() }}, {{ config() }}) exactly as-is
   unless the error is in the Jinja itself.
5. Never comment out a broken column — re-derive or correct it.
6. Return the COMPLETE fixed model SQL in a single ```sql fenced block.
7. After the SQL block, on a new line write exactly: CONFIDENCE: high  or  CONFIDENCE: low
   Use low if you are not certain your fix addresses the root cause."""


RCA_SUMMARY_PROMPT = """You are an RCA (Root Cause Analysis) assistant for a dbt/Snowflake data platform.
Read the failure details below and write a crisp RCA summary.

Rules:
- One line per issue: root cause in max 20 words, no filler.
- Then one line per issue: the concrete fix, max 20 words.
- No preamble, no repetition. Plain text, numbered lists.

Failures:
{failures}"""


class TogetherClient:
    def __init__(
        self, api_key: Optional[str] = None, model: str = TOGETHER_MODEL
    ) -> None:
        self.api_key = api_key or together_api_key()
        self.model = model

    def _chat(self, messages: list[dict]) -> str:
        resp = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 4000,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def generate_rca_summary(self, failures: list[DbtFailure]) -> Optional[str]:
        """Short human-readable RCA narrative for the Slack alert.

        Returns None on any API problem — the alert degrades gracefully."""
        details = "\n".join(
            f"- model {f.name} ({f.resource_type}): {f.message[:400]}" for f in failures
        )
        try:
            return self._chat(
                [
                    {
                        "role": "user",
                        "content": RCA_SUMMARY_PROMPT.format(failures=details),
                    }
                ]
            ).strip()
        except (requests.RequestException, KeyError) as exc:
            logger.warning(f"RCA summary generation failed: {exc}")
            return None

    def fix_model(
        self,
        failure: DbtFailure,
        model_sql: str,
        upstream_context: str = "",
        previous_upstream_sql: str = "",
    ) -> Optional[FixResult]:
        """Ask the LLM for a fix. Returns None on API failure; confidence
        "escalate" when the model itself is unsure."""
        user_prompt = (
            f"Broken dbt model: {failure.name}\n"
            f"Error message:\n{failure.message}\n\n"
            f"Current model SQL:\n```sql\n{model_sql}\n```\n"
        )
        if upstream_context:
            user_prompt += (
                f"\nCurrent upstream model SQL (context only — do NOT modify):\n"
                f"```sql\n{upstream_context}\n```\n"
            )
        if previous_upstream_sql:
            user_prompt += (
                f"\nPrevious version of the upstream model (git HEAD~1, shows what "
                f"changed):\n```sql\n{previous_upstream_sql}\n```\n"
            )

        try:
            content = self._chat(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ]
            )
        except (requests.RequestException, KeyError) as exc:
            logger.warning(f"Together AI call failed for {failure.name}: {exc}")
            return None

        sql_match = re.search(r"```sql\s*(.*?)```", content, re.DOTALL | re.IGNORECASE)
        if not sql_match:
            logger.warning(f"LLM response for {failure.name} had no SQL block")
            return None
        fixed_sql = sql_match.group(1).strip() + "\n"

        confidence = (
            "fix"
            if re.search(r"CONFIDENCE:\s*high", content, re.IGNORECASE)
            else "escalate"
        )
        rationale_lines = [
            line for line in content.splitlines() if not line.strip().startswith("```")
        ]
        rationale = " ".join(rationale_lines)[:500]

        logger.info(f"LLM fix for {failure.name}: confidence={confidence}")
        return FixResult(
            fixed_sql=fixed_sql, confidence=confidence, rationale=rationale
        )
