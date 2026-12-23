"""Static configuration: environment variables, paths and constants.

Importing this module has no side effects beyond reading the environment. Folders are
created and validated at startup by `dogbot.startup`.
"""
import datetime
import os
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent


def _channel_id(name: str) -> int | None:
    # discord.py caches channels by integer id: a string id never hits the cache, so every
    # loop run would call the REST API.
    raw = os.getenv(name, "").strip()
    return int(raw) if raw.isdigit() else None


def _path(name: str, default: Path) -> Path:
    raw = os.getenv(name, "").strip()
    return Path(raw).expanduser().resolve() if raw else default


DISCORD_TOKEN: str | None = os.getenv("DISCORD_TOKEN")
DISCORD_PIC_CHANNEL: int | None = _channel_id("DISCORD_PIC_CHANNEL")
DISCORD_GAMENIGHT_CHANNEL: int | None = _channel_id("DISCORD_GAMENIGHT_CHANNEL")

# Google Drive id of the spreadsheet holding the next game night.
GAMENIGHT_SHEET_ID: str | None = os.getenv("GAMENIGHT_SHEET_ID")

# Where the pictures served by the bot live. The installed package is not in the project
# folder (docker image), so the container sets PICTURES_DIR explicitly.
PICTURES_DIR: Path = _path("PICTURES_DIR", PROJECT_ROOT / "pic")
SECRET_PICTURES_DIR: Path = PICTURES_DIR / "secret"

# Drop folders: pictures put there are converted and moved to the folders above at startup.
PICTURES_INPUT_FOLDER: Path = _path("PICTURES_INPUT_FOLDER", PROJECT_ROOT / "input")
SECRET_PICTURES_INPUT_FOLDER: Path = _path("SECRET_PICTURES_INPUT_FOLDER", PROJECT_ROOT / "input" / "secret")

# Daily schedule (naive times are UTC for discord.ext.tasks).
DAILY_PICTURE_TIME = datetime.time(hour=9, minute=0)
GAMENIGHT_TIME = datetime.time(hour=8, minute=0)

# Daily picture roll: rolling the maximum picks a picture from the secret folder.
ROLL_MAX: int = 50
SECRET_MESSAGE: str = "LEGENDARY PULL! YOU GOT A SECRET DOG"

# Converted pictures
JPEG_QUALITY: int = 90
