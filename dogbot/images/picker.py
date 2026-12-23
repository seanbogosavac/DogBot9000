"""Choose the picture of the day."""
import logging
import random
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from dogbot import settings, state

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DailyPick:
    path: Path
    message: str
    kind: str  # "normal" or "secret": the folder the picture comes from
    start_over: bool  # every picture of the folder was already posted: the cycle starts again


def roll() -> int:
    return random.randint(1, settings.ROLL_MAX)


def pick_daily_image(rolled: int | None = None, skip: Collection[str] = ()) -> DailyPick | None:
    """Pick a picture; a maximum roll draws from the secret folder.

    Every picture of a folder is posted once before any of them comes back, and the first one of a
    new cycle is never the last one of the previous. `skip` holds names to leave out (pictures that
    could not be sent). Returns None (after logging why) when there is nothing to post.
    """
    rolled = roll() if rolled is None else rolled
    logger.info("Roll result: %s", rolled)

    if rolled == settings.ROLL_MAX:
        logger.info("Secret dog triggered!")
        kind, folder, message = "secret", settings.SECRET_PICTURES_DIR, settings.SECRET_MESSAGE
    else:
        kind, folder, message = "normal", settings.PICTURES_DIR, ""

    logger.debug("Using folder: %s", folder)

    if not folder.is_dir():
        logger.error("Folder does not exist: %s", folder)
        return None

    images = [
        path for path in folder.iterdir()
        if path.is_file() and not path.name.startswith(".") and path.name not in skip
    ]
    if not images:
        logger.warning("No images found in folder: %s", folder)
        return None

    posted = state.posted_pictures(kind)
    candidates = [path for path in images if path.name not in posted]
    start_over = not candidates
    if start_over:
        logger.info("Every picture of %s was posted: starting a new cycle", folder)
        candidates = [path for path in images if path.name != (posted[-1] if posted else None)] or images

    image = random.choice(candidates)
    logger.info("Selected image: %s", image.name)
    return DailyPick(path=image, message=message, kind=kind, start_over=start_over)


def mark_posted(pick: DailyPick) -> None:
    state.record_picture(pick.kind, pick.path.name, pick.start_over)
