Create a Python script for: $ARGUMENTS

---

## Step 1 — Classify the Script

Based on $ARGUMENTS, determine where this belongs:

| Purpose | Location |
|---------|----------|
| Load data from a source into Snowflake | `python/ingestion/` |
| Transform or validate data | `python/transformation/` |
| Utility / shared helper | `python/utils/` |
| One-off operational script | `scripts/` |
| Workflow automation (Jira/GitHub/Confluence) | `workflow/` |

If unclear, ask.

---

## Step 2 — Read Existing Patterns

Before writing, read at least one existing script from the target folder to understand conventions:
```bash
cat python/ingestion/load_csv_to_snowflake.py
# or
cat python/transformation/data_quality.py
# or
cat workflow/jira_workflow.py
```

---

## Step 3 — Write the Script

Requirements:
- **Imports**: stdlib first, then third-party, then local (`python/utils/`)
- **Type hints**: on every public function signature
- **Logging**: use `from python.utils.logger import get_logger` — no bare `print()`
- **Config**: use `from python.utils.config import require, get` — no `os.environ` directly
- **Snowflake**: use `from python.utils.snowflake_conn import execute_query, snowflake_cursor`
- **CLI**: use `click` for any script that takes arguments
- **Error handling**: only at system boundaries (file I/O, external API calls); don't wrap internal logic

Template for a new script:
```python
"""One-line description of what this script does.

Usage:
  python <path> --arg value
"""
from __future__ import annotations

import sys
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parents[N]))  # N = depth to repo root
from python.utils.logger import get_logger
from python.utils.config import require, get

logger = get_logger(__name__)


def <main_function>(<typed_params>) -> <return_type>:
    ...


@click.command()
@click.option("--<arg>", required=True, help="...")
def main(<arg>: str):
    result = <main_function>(<arg>)
    logger.info(f"Done: {result}")


if __name__ == "__main__":
    main()
```

---

## Step 4 — Write the Unit Test

Create `python/tests/test_<script_name>.py`:

```python
import pytest
from unittest.mock import patch, MagicMock

from python.<subpackage>.<module> import <function_to_test>


@patch("python.<subpackage>.<module>.<dependency>")
def test_<function>_<scenario>(mock_dep):
    mock_dep.return_value = <expected_return>
    result = <function_to_test>(<args>)
    assert result == <expected>
```

Rules:
- Mock at the boundary: `execute_query`, `requests.get`, `open`, not internal functions
- Cover: happy path, empty result, error/exception case
- Use `conftest.py` fixtures for env vars (already set up in `python/tests/conftest.py`)

---

## Step 5 — Run the Tests

```bash
make py-test
# or specifically:
python -m pytest python/tests/test_<script_name>.py -v
```

All tests must pass.

---

## Step 6 — Report

Tell the user:
1. File created + its location
2. How to run it (CLI usage)
3. What tests were written and their coverage
4. Any environment variables it requires (check against `.env.example`)
