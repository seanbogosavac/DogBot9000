"""Startup checks and folder preparation, run once before the bot connects."""
import logging
from pathlib import Path

from dogbot import settings

logger = logging.getLogger(__name__)


def prepare_folders() -> list[str]:
    """Create the picture and drop folders; return the problems found (empty when all is well)."""
    errors: list[str] = []

    destinations = {settings.PICTURES_DIR, settings.SECRET_PICTURES_DIR}
    for name, folder in [
        ("PICTURES_INPUT_FOLDER", settings.PICTURES_INPUT_FOLDER),
        ("SECRET_PICTURES_INPUT_FOLDER", settings.SECRET_PICTURES_INPUT_FOLDER),
    ]:
        if folder in destinations:
            errors.append(f"{name} must not point to a destination folder: {folder}")

    if errors:
        return errors

    for folder in [
        settings.PICTURES_DIR,
        settings.SECRET_PICTURES_DIR,
        settings.PICTURES_INPUT_FOLDER,
        settings.SECRET_PICTURES_INPUT_FOLDER,
    ]:
        error = _ensure_folder(folder)
        if error:
            errors.append(error)
    return errors


def _ensure_folder(folder: Path) -> str | None:
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return f"Cannot create folder {folder}: {e}"
    return None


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
