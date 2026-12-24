"""``python -m neuralink_bot`` entrypoint."""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram.exceptions import TelegramUnauthorizedError

from .app import run
from .config import Config, ConfigError
from .scenario import ScenarioError

logger = logging.getLogger(__name__)


def main() -> int:
    try:
        config = Config.from_env()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=config.log_level,
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )

    try:
        asyncio.run(run(config))
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
        return 0
    except TelegramUnauthorizedError:
        logger.error("Telegram rejected the token. Check BOT_TOKEN in .env.")
        return 3
    except ScenarioError as exc:
        logger.error("Invalid scenario: %s", exc)
        return 4
    except Exception:
        logger.exception("Bot stopped because of an unexpected error.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
