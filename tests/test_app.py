from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher

from neuralink_bot import app as app_module
from neuralink_bot.config import BASE_DIR, Config


def test_run_wires_dispatcher_and_starts_polling(monkeypatch, tmp_path) -> None:
    config = Config(
        token="123456:secret",
        db_path=tmp_path / "sessions.sqlite3",
        scenario_path=BASE_DIR / "scenario.json",
        outcome_mode="random",
        log_level=logging.INFO,
    )
    recorded: dict[str, object] = {}

    async def fake_set_my_commands(self, commands, **kwargs):
        recorded["commands"] = [command.command for command in commands]

    async def fake_start_polling(self, bot, **kwargs):
        recorded["allowed_updates"] = kwargs.get("allowed_updates")
        recorded["workflow_keys"] = sorted(
            key for key in ("scenario", "store", "engine") if key in self.workflow_data
        )

    monkeypatch.setattr(Bot, "set_my_commands", fake_set_my_commands)
    monkeypatch.setattr(Dispatcher, "start_polling", fake_start_polling)

    asyncio.run(app_module.run(config))

    assert recorded["commands"] == ["start", "about", "principles", "help"]
    assert recorded["allowed_updates"] == ["callback_query", "message"]
    assert recorded["workflow_keys"] == ["engine", "scenario", "store"]
    assert (tmp_path / "sessions.sqlite3").exists()
