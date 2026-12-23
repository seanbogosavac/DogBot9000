"""Start the bot: `python -m dogbot`."""
import argparse
import logging

from dogbot import settings, startup
from dogbot.bot.bot_runner import bot
from dogbot.images.importer import enable_heic_support
from dogbot.logging_config import setup_logging
from dogbot.version import version_string

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dogbot", description="Discord bot that posts a daily dog picture")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version_string()}")
    parser.parse_args(argv)

    setup_logging()

    errors = startup.validate_settings()
    if errors:
        logger.error("Startup validation failed: %s", errors)
        raise SystemExit(1)
    startup.warn_about_optional_settings()
    enable_heic_support()

    logger.info("Starting DogBot9000 %s...", version_string())
    assert settings.DISCORD_TOKEN is not None  # guaranteed by validate_settings
    bot.run(settings.DISCORD_TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
