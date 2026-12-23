"""What the bot remembers between restarts, kept in a small JSON file.

The file is read and written whole: it only holds a few dozen short entries. A missing or
corrupted file is the same as an empty one, so a bad state can never stop the bot.
"""
import json
import logging
import os
from datetime import date
from pathlib import Path

from dogbot import settings

logger = logging.getLogger(__name__)

# How many pictures of a folder are remembered at most (more than any realistic collection).
MAX_REMEMBERED = 100_000


def _path() -> Path:
    return settings.PICTURES_DIR / settings.STATE_FILENAME


def load() -> dict:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logger.warning("Unreadable state file %s, starting from an empty state", _path())
        return {}
    return data if isinstance(data, dict) else {}


def save(state: dict) -> None:
    """Write the state; a failure is logged and never raised."""
    path = _path()
    partial = path.with_name(f"{path.name}.part")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        partial.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(partial, path)
    except OSError:
        logger.exception("Could not save the state file %s", path)
        partial.unlink(missing_ok=True)


def last_post_date(job: str) -> date | None:
    try:
        return date.fromisoformat(load()["last_post"][job])
    except (KeyError, TypeError, ValueError):
        return None


def record_post(job: str, day: date) -> None:
    state = load()
    last_post = state.get("last_post")
    state["last_post"] = {**(last_post if isinstance(last_post, dict) else {}), job: day.isoformat()}
    save(state)


def posted_pictures(kind: str) -> list[str]:
    """Names of the pictures of this folder posted since it was last used up, oldest first."""
    try:
        names = load()["posted"][kind]
    except (KeyError, TypeError):
        return []
    return [name for name in names if isinstance(name, str)] if isinstance(names, list) else []


def record_picture(kind: str, name: str, start_over: bool) -> None:
    """Remember a posted picture; `start_over` forgets the previous ones (the folder was used up)."""
    state = load()
    posted = state.get("posted")
    posted = posted if isinstance(posted, dict) else {}
    names = [] if start_over else posted_pictures(kind)
    posted[kind] = [*names, name][-MAX_REMEMBERED:]
    state["posted"] = posted
    save(state)
