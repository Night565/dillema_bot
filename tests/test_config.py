from __future__ import annotations

import logging

import pytest

from neuralink_bot import config as config_module
from neuralink_bot.config import Config, ConfigError


def _config(outcome_mode: str) -> Config:
    return Config(
        token="123456:secret",
        db_path=config_module.DEFAULT_DB_PATH,
        scenario_path=config_module.DEFAULT_SCENARIO_PATH,
        outcome_mode=outcome_mode,
        log_level=logging.INFO,
    )


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("random", None), ("first", 0), ("second", 1)],
)
def test_forced_outcome(mode: str, expected: int | None) -> None:
    assert _config(mode).forced_outcome == expected


def test_from_env_accepts_story_aliases(monkeypatch) -> None:
    monkeypatch.setattr(config_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("BOT_TOKEN", "123456:secret")
    monkeypatch.setenv("OUTCOME_MODE", "success")

    config = Config.from_env()

    assert config.outcome_mode == "first"
    assert config.forced_outcome == 0
    assert config.log_level == logging.INFO


def test_from_env_requires_token(monkeypatch) -> None:
    monkeypatch.setattr(config_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)

    with pytest.raises(ConfigError, match="BOT_TOKEN"):
        Config.from_env()


def test_from_env_rejects_malformed_token(monkeypatch) -> None:
    monkeypatch.setattr(config_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("BOT_TOKEN", "not-a-token")

    with pytest.raises(ConfigError, match="does not look like"):
        Config.from_env()


def test_from_env_rejects_unknown_mode(monkeypatch) -> None:
    monkeypatch.setattr(config_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("BOT_TOKEN", "123456:secret")
    monkeypatch.setenv("OUTCOME_MODE", "coinflip")

    with pytest.raises(ConfigError, match="OUTCOME_MODE"):
        Config.from_env()


def test_from_env_rejects_unknown_log_level(monkeypatch) -> None:
    monkeypatch.setattr(config_module, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("BOT_TOKEN", "123456:secret")
    monkeypatch.setenv("LOG_LEVEL", "LOUD")

    with pytest.raises(ConfigError, match="LOG_LEVEL"):
        Config.from_env()
