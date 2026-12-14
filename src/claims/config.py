"""Load model settings (model name and Groq API key) from the project's .env file.

The .env file is looked up in the project root first (so the CLI works from any working
directory), then in the current directory. Environment variables `CLAIMS_MODEL` and
`GROQ_API_KEY` are used for any setting the .env file does not provide.

The optional `input-folder` key (or `CLAIMS_INPUT_FOLDER`) sets the default claims folder,
so a machine-specific path lives in the git-ignored .env file instead of the code.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

# src/claims/config.py -> project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_ENV_VAR = "CLAIMS_MODEL"
API_KEY_ENV_VAR = "GROQ_API_KEY"
INPUT_FOLDER_ENV_VAR = "CLAIMS_INPUT_FOLDER"


class ConfigError(Exception):
    """Raised when a required setting is missing from .env."""


@dataclass(frozen=True)
class Settings:
    """Model connection settings. The API key is never included in repr."""

    model: str
    api_key: str

    def __repr__(self) -> str:
        return f"Settings(model={self.model!r}, api_key='***')"


def find_env_file() -> Path | None:
    """Return the .env file in the project root, else in the current directory, else None."""
    for candidate in (PROJECT_ROOT / ".env", Path.cwd() / ".env"):
        if candidate.is_file():
            return candidate
    return None


def _read_env(env_path: Path | None) -> dict[str, str]:
    """Return the stripped key/value pairs of `env_path`, or of the file `find_env_file()` finds."""
    path = env_path if env_path is not None else find_env_file()
    raw = dotenv_values(path) if path is not None else {}
    return {key: (value or "").strip() for key, value in raw.items()}


def load_input_folder(env_path: Path | None = None) -> Path | None:
    """Return the default claims folder from `input-folder` in .env, or None if not set.

    Falls back to the `CLAIMS_INPUT_FOLDER` environment variable.
    """
    value = (
        _read_env(env_path).get("input-folder") or os.environ.get(INPUT_FOLDER_ENV_VAR, "").strip()
    )
    return Path(value) if value else None


def load_settings(env_path: Path | None = None) -> Settings:
    """Read `model` and the Groq API key (`groq-api-key`, or `api-key`).

    Uses `env_path` if given, otherwise the file from `find_env_file()`. Settings missing
    from the file fall back to the `CLAIMS_MODEL` and `GROQ_API_KEY` environment variables.
    """
    values = _read_env(env_path)
    model = values.get("model") or os.environ.get(MODEL_ENV_VAR, "").strip()
    api_key = (
        values.get("groq-api-key")
        or values.get("api-key")
        or os.environ.get(API_KEY_ENV_VAR, "").strip()
    )
    if not model:
        raise ConfigError("missing 'model' in .env")
    if not api_key:
        raise ConfigError("missing 'groq-api-key' in .env")
    return Settings(model=model, api_key=api_key)
