"""App configuration: where the data files live, and the settings read from the environment.

Paths are fixed (everything is built into backend/data/ by the scripts). Settings that can
change per deployment are pydantic-settings classes, read from the environment or .env.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

# Git-ignored; built by scripts/build_kle.py and scripts/build_index.py.
DATA_DIR = BACKEND_DIR / "data"
RAW_DIR = DATA_DIR / "raw"  # the downloaded KLE XML
EMNEPLAN_FILE = DATA_DIR / "kle_emneplan.jsonl"
HANDLINGSFACETTER_FILE = DATA_DIR / "kle_handlingsfacetter.jsonl"
INDEX_DIR = DATA_DIR / "index"
EVAL_SET_FILE = DATA_DIR / "eval_set.csv"


class AppSettings(BaseSettings):
    """General settings, read from the environment or backend/.env (e.g. LOG_LEVEL)."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    log_level: str = "INFO"  # for the app's own loggers (app.*); e.g. DEBUG, WARNING


class LLMSettings(BaseSettings):
    """Read from the LLM_* variables (environment or .env), e.g. LLM_ENABLED, LLM_MODEL."""

    # backend/.env, wherever the app or a script is started from.
    model_config = SettingsConfigDict(
        env_prefix="LLM_", env_file=BACKEND_DIR / ".env", extra="ignore"
    )

    enabled: bool = False

    model: str = "google/gemma-4-26B-A4B-it"
    provider: str = "auto"
    timeout: float = 10.0  # seconds before /api/classify falls back to search
    candidates: int = 30  # Search results the LLM chooses among
