"""Startup checks and folder preparation, run once before the bot connects."""
import logging

from dogbot import settings

logger = logging.getLogger(__name__)


def prepare_folders() -> list[str]:
    """Create the picture folders; return the problems found (empty when all is well)."""
    errors: list[str] = []
    for folder in [settings.PICTURES_DIR, settings.SECRET_PICTURES_DIR]:
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            errors.append(f"Cannot create folder {folder}: {e}")
    return errors


def validate_settings() -> list[str]:
    """Problems that prevent the bot from running at all."""
    errors = prepare_folders()
    if not settings.DISCORD_TOKEN:
        errors.append("DISCORD_TOKEN is not set")
    return errors


def warn_about_optional_settings() -> None:
    """Missing settings that only disable one of the daily posts."""
    if settings.DISCORD_PIC_CHANNEL is None:
        logger.error("DISCORD_PIC_CHANNEL is missing or is not a numeric channel id")
    if settings.DISCORD_GAMENIGHT_CHANNEL is None:
        logger.error("DISCORD_GAMENIGHT_CHANNEL is missing or is not a numeric channel id")
    if not settings.GAMENIGHT_SHEET_ID:
        logger.error("GAMENIGHT_SHEET_ID is not set")
