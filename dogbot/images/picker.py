"""Choose the picture of the day."""
import logging
import random
from dataclasses import dataclass
from pathlib import Path

from dogbot import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DailyPick:
    path: Path
    message: str


def roll() -> int:
    return random.randint(1, settings.ROLL_MAX)


def pick_daily_image(rolled: int | None = None) -> DailyPick | None:
    """Pick a random picture; a maximum roll draws from the secret folder.

    Returns None (after logging why) when the folder is missing or empty.
    """
    rolled = roll() if rolled is None else rolled
    logger.info("Roll result: %s", rolled)

    if rolled == settings.ROLL_MAX:
        logger.info("Secret dog triggered!")
        folder, message = settings.SECRET_PICTURES_DIR, settings.SECRET_MESSAGE
    else:
        folder, message = settings.PICTURES_DIR, ""

    logger.debug("Using folder: %s", folder)

    if not folder.is_dir():
        logger.error("Folder does not exist: %s", folder)
        return None

    images = [path for path in folder.iterdir() if path.is_file() and not path.name.startswith(".")]
    if not images:
        logger.warning("No images found in folder: %s", folder)
        return None

    image = random.choice(images)
    logger.info("Selected image: %s", image.name)
    return DailyPick(path=image, message=message)
