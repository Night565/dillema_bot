"""Environment configuration for the bot."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SCENARIO_PATH = BASE_DIR / "scenario.json"
DEFAULT_DB_PATH = BASE_DIR / "data" / "sessions.sqlite3"

_OUTCOME_MODES = {
    "random": "random",
    "first": "first",
    "second": "second",
    # Friendly aliases for this scenario: the first branch is the decoder
    # working correctly, the second is the decoder misreading a signal.
    "success": "first",
    "failure": "second",
}


class ConfigError(ValueError):
    """Raised when the environment is missing required settings."""


@dataclass(frozen=True, slots=True)
class Config:
    token: str
    db_path: Path
    scenario_path: Path
    outcome_mode: str
    log_level: int
    api_ip: str | None = None

    @property
    def forced_outcome(self) -> int | None:
        """0-based branch index forced for the outcome fork, or None for random."""
        if self.outcome_mode == "first":
            return 0
        if self.outcome_mode == "second":
            return 1
        return None

    @classmethod
    def from_env(cls) -> Config:
        load_dotenv(BASE_DIR / ".env")

        token = (os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        if not token:
            raise ConfigError(
                "BOT_TOKEN is not set. Copy .env.example to .env and paste the token "
                "from @BotFather."
            )
        if ":" not in token:
            raise ConfigError(
                "BOT_TOKEN does not look like a Telegram bot token (expected '<digits>:<secret>')."
            )

        scenario_path = _resolve_path(os.getenv("SCENARIO_PATH"), DEFAULT_SCENARIO_PATH)
        db_path = _resolve_path(os.getenv("DB_PATH"), DEFAULT_DB_PATH)
        if not scenario_path.is_file():
            raise ConfigError(f"Scenario file not found: {scenario_path}")

        raw_mode = (os.getenv("OUTCOME_MODE") or "random").strip().lower()
        if raw_mode not in _OUTCOME_MODES:
            raise ConfigError(
                f"Unsupported OUTCOME_MODE {raw_mode!r}. Use one of: "
                f"{', '.join(sorted(_OUTCOME_MODES))}."
            )

        raw_level = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
        log_level = logging.getLevelNamesMapping().get(raw_level)
        if log_level is None:
            raise ConfigError(f"Unsupported LOG_LEVEL {raw_level!r}.")

        api_ip = (os.getenv("TELEGRAM_API_IP") or "").strip() or None

        return cls(
            token=token,
            db_path=db_path,
            scenario_path=scenario_path,
            outcome_mode=_OUTCOME_MODES[raw_mode],
            log_level=log_level,
            api_ip=api_ip,
        )


def _resolve_path(value: str | None, default: Path) -> Path:
    if not value:
        return default
    path = Path(value).expanduser()
    return path if path.is_absolute() else (BASE_DIR / path)
