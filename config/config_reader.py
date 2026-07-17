"""Loads config/environments/<env>.yaml into a dict, resolving ${VAR}
placeholders (e.g. passwords) against values from .env / the OS environment.

Environment name resolution order:
  1. explicit env_name argument (e.g. passed from a pytest --env CLI option)
  2. ENV variable (works both for local `ENV=qa pytest ...` and CI/CD
     pipelines that set env vars on the agent/job)
  3. DEFAULT_ENV
"""
import os
import re
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ENVIRONMENTS_DIR = Path(__file__).parent / "environments"
DEFAULT_ENV = "qa"
ENV_VAR_PATTERN = re.compile(r"\$\{([^}^{]+)\}")

load_dotenv()

_config_cache: dict[str, dict] = {}


def get_environment_name() -> str:
    return os.environ.get("ENV", DEFAULT_ENV).strip().lower()


def _resolve_value(value: Any) -> Any:
    if isinstance(value, str):
        match = ENV_VAR_PATTERN.fullmatch(value.strip())
        if not match:
            return value
        var_name = match.group(1)
        resolved = os.environ.get(var_name)
        if resolved is None:
            raise EnvironmentError(
                f"Environment variable '{var_name}' referenced in config is not "
                f"set. Add it to your .env file or CI secrets."
            )
        return resolved
    if isinstance(value, dict):
        return {key: _resolve_value(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_resolve_value(val) for val in value]
    return value


def load_config(env_name: str | None = None) -> dict:
    env_name = (env_name or get_environment_name()).strip().lower()
    config_path = ENVIRONMENTS_DIR / f"{env_name}.yaml"

    if not config_path.exists():
        available = ", ".join(sorted(p.stem for p in ENVIRONMENTS_DIR.glob("*.yaml")))
        raise FileNotFoundError(
            f"No environment file found for '{env_name}' at {config_path}. "
            f"Available environments: {available}"
        )

    with open(config_path, "r") as f:
        raw_config = yaml.safe_load(f) or {}

    return _resolve_value(raw_config)


def get_config(env_name: str | None = None) -> dict:
    """Cached accessor so each environment's yaml is parsed only once per run."""
    resolved_name = (env_name or get_environment_name()).strip().lower()
    if resolved_name not in _config_cache:
        _config_cache[resolved_name] = load_config(resolved_name)
    return _config_cache[resolved_name]