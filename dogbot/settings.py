"""Static configuration: environment variables, paths and constants.

Importing this module has no side effects beyond reading the environment. Folders are
created and validated at startup by `dogbot.startup`.
"""
import datetime
import os
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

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

# Pictures are added through the web page (see dogbot.web). It has no authentication: only expose
# its port on a trusted network.
WEB_HOST: str = os.getenv("WEB_HOST", "").strip() or "127.0.0.1"
WEB_PORT: int = int(os.getenv("WEB_PORT", "").strip() or 8080)
WEB_MAX_UPLOAD_MB: int = int(os.getenv("WEB_MAX_UPLOAD_MB", "").strip() or 2048)

# Cache of the gallery thumbnails (can be deleted at any time).
THUMBNAILS_DIR: Path = _path("THUMBNAILS_DIR", Path(tempfile.gettempdir()) / "dogbot-thumbnails")

# Daily schedule: 10:00 in Paris all year long (the time zone follows summer time, so the posts
# do not drift by an hour when the clocks change).
TIMEZONE = ZoneInfo("Europe/Paris")
DAILY_PICTURE_TIME = datetime.time(hour=10, minute=0, tzinfo=TIMEZONE)
GAMENIGHT_TIME = datetime.time(hour=10, minute=0, tzinfo=TIMEZONE)

# What the bot remembers between restarts (pictures already posted, last post dates). It lives
# in the pictures folder, which is the one mounted folder that survives redeployments.
STATE_FILENAME: str = ".dogbot-state.json"

# A picture is attempted this many times (a different one each time) before giving up for the day.
POST_ATTEMPTS: int = 3

# Daily picture roll: rolling the maximum picks a picture from the secret folder.
ROLL_MAX: int = 50
SECRET_MESSAGE: str = "LEGENDARY PULL! YOU GOT A SECRET DOG"

# Converted pictures. Discord refuses attachments over 10 MB: bigger pictures are downsized
# when they are imported.
JPEG_QUALITY: int = 90
MAX_PICTURE_BYTES: int = 9_500_000

# Two pictures are duplicates when their 256-bit fingerprints differ by at most this many bits
# and their average colours are close (see dogbot.images.duplicates).
DUPLICATE_MAX_DISTANCE: int = 12
DUPLICATE_MAX_COLOR_GAP: int = 12

# Uploaded videos are expected to be iPhone live photos (a few seconds): one frame is kept and
# longer videos are rejected.
VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mov", ".mp4", ".m4v"})
LIVE_PHOTO_MAX_SECONDS: float = 5.0

# Limits applied to uploaded zip archives
ZIP_MAX_FILES: int = 5000
ZIP_MAX_UNCOMPRESSED_MB: int = 8192
