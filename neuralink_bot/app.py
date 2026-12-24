"""Application assembly and polling entrypoint."""

from __future__ import annotations

import logging
import ssl

import certifi
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, ErrorEvent
from aiohttp import ClientSession

from .config import Config
from .engine import DilemmaEngine
from .handlers import build_router
from .scenario import load_scenario
from .storage import SqliteSessionStore

logger = logging.getLogger(__name__)

COMMANDS = [
    BotCommand(command="start", description="Start or restart the dilemma"),
    BotCommand(command="about", description="About the scenario"),
    BotCommand(command="principles", description="Browse the ACM principles"),
    BotCommand(command="help", description="How to play"),
]


class DirectIPSession(AiohttpSession):
    """Connect to Telegram API by IP with the Host header set explicitly.

    Works around network filters that drop TLS handshakes with SNI
    ``api.telegram.org``: SNI uses the IP address, while the certificate chain
    is still verified against the system CA bundle.
    """

    _API_HOST = "api.telegram.org"

    def __init__(self, ip: str) -> None:
        super().__init__(api=TelegramAPIServer.from_base(f"https://{ip}"))
        context = ssl.create_default_context(cafile=certifi.where())
        context.check_hostname = False
        self._connector_init["ssl"] = context

    async def create_session(self) -> ClientSession:
        session = await super().create_session()
        session.headers["Host"] = self._API_HOST
        return session


async def run(config: Config) -> None:
    scenario = load_scenario(config.scenario_path)
    store = SqliteSessionStore(config.db_path)
    engine = DilemmaEngine(scenario, forced_outcome=config.forced_outcome)

    session = (
        DirectIPSession(config.api_ip)
        if config.api_ip
        else AiohttpSession()
    )
    bot = Bot(
        token=config.token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()
    dispatcher["scenario"] = scenario
    dispatcher["store"] = store
    dispatcher["engine"] = engine
    dispatcher.include_router(build_router())

    @dispatcher.errors()
    async def on_error(event: ErrorEvent) -> bool:
        logger.error("Update %s failed", event.update.update_id, exc_info=event.exception)
        return True

    try:
        await bot.set_my_commands(COMMANDS)
        logger.info(
            "Polling as bot %s | scenario=%s | outcome_mode=%s",
            bot.id,
            scenario.scenario_id,
            config.outcome_mode,
        )
        await dispatcher.start_polling(bot, allowed_updates=dispatcher.resolve_used_update_types())
    finally:
        await bot.session.close()
