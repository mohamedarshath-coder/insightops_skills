import os
from pathlib import Path

from dotenv import load_dotenv

_loaded = False


def load_config() -> None:
    global _loaded
    if _loaded:
        return
    env_path = Path(__file__).parents[2] / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    _loaded = True


def require(key: str) -> str:
    load_config()
    value = os.getenv(key)
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. Check your .env file."
        )
    return value


def get(key: str, default: str = "") -> str:
    load_config()
    return os.getenv(key, default)
