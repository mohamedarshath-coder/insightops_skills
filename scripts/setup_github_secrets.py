"""Push all required GitHub Actions secrets from .env to the repository.

Usage:
  python scripts/setup_github_secrets.py

Requires: pip install PyNaCl python-dotenv requests
"""

from __future__ import annotations

import os
import sys
from base64 import b64encode
from pathlib import Path

import requests
from nacl import encoding, public

sys.path.insert(0, str(Path(__file__).parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).parents[1] / ".env")


def _encrypt(public_key_b64: str, secret_value: str) -> str:
    pk = public.PublicKey(public_key_b64.encode(), encoding.Base64Encoder())
    box = public.SealedBox(pk)
    encrypted = box.encrypt(secret_value.encode())
    return b64encode(encrypted).decode()


def push_secret(
    session: requests.Session,
    api_base: str,
    key_id: str,
    pk_b64: str,
    name: str,
    value: str,
) -> None:
    if not value:
        print(f"  SKIP  {name} (value is empty)")
        return
    encrypted = _encrypt(pk_b64, value)
    r = session.put(
        f"{api_base}/secrets/{name}",
        json={"encrypted_value": encrypted, "key_id": key_id},
    )
    r.raise_for_status()
    print(f"  OK    {name}")


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPO")
    if not token or not repo:
        sys.exit("GITHUB_TOKEN and GITHUB_REPO must be set in .env")

    api_base = f"https://api.github.com/repos/{repo}/actions"
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
    )

    # Get repo public key for secret encryption
    r = session.get(f"{api_base}/secrets/public-key")
    r.raise_for_status()
    pk_data = r.json()
    key_id = pk_data["key_id"]
    pk_b64 = pk_data["key"]

    # Map: GitHub secret name → .env variable name
    # Staging and prod share the same Snowflake account/Databricks workspace for this project.
    secret_map = {
        # Snowflake — staging (used by deploy_staging.yml, reusable_dbt.yml)
        "SNOWFLAKE_ACCOUNT": "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER": "SNOWFLAKE_USER",
        "SNOWFLAKE_PASSWORD": "SNOWFLAKE_PASSWORD",
        # Snowflake — prod (used by deploy_prod.yml, dbt_prod.yml)
        "SNOWFLAKE_ACCOUNT_PROD": "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER_PROD": "SNOWFLAKE_USER",
        "SNOWFLAKE_PASSWORD_PROD": "SNOWFLAKE_PASSWORD",
        # Databricks — staging
        "DATABRICKS_HOST_STAGING": "DATABRICKS_HOST",
        "DATABRICKS_TOKEN_STAGING": "DATABRICKS_TOKEN",
        # Databricks — prod
        "DATABRICKS_HOST_PROD": "DATABRICKS_HOST",
        "DATABRICKS_TOKEN_PROD": "DATABRICKS_TOKEN",
        # Jira / Confluence (used by workflow scripts called from CI)
        "JIRA_BASE_URL": "JIRA_BASE_URL",
        "JIRA_EMAIL": "JIRA_EMAIL",
        "JIRA_API_TOKEN": "JIRA_API_TOKEN",
        "CONFLUENCE_BASE_URL": "CONFLUENCE_BASE_URL",
        "CONFLUENCE_EMAIL": "CONFLUENCE_EMAIL",
        "CONFLUENCE_API_TOKEN": "CONFLUENCE_API_TOKEN",
        "CONFLUENCE_SPACE_KEY": "CONFLUENCE_SPACE_KEY",
    }

    print(f"Pushing {len(secret_map)} secrets to {repo}...\n")
    for gh_name, env_name in secret_map.items():
        value = os.environ.get(env_name, "")
        push_secret(session, api_base, key_id, pk_b64, gh_name, value)

    print(f"\nDone. Visit: https://github.com/{repo}/settings/secrets/actions")


if __name__ == "__main__":
    main()
