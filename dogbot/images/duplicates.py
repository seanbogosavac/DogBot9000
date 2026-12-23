"""Spot a picture that the bot already has.

Pictures are converted (and sometimes downsized) when imported, so the same photo is never
byte-identical to its upload. A picture is therefore recognised by a small fingerprint of what
it looks like: a 16x16 gradient hash (robust to re-encoding and resizing) plus its average colour
(so that two flat, featureless pictures of different colours are not mistaken for each other).
"""
import logging
from pathlib import Path

from PIL import Image, ImageOps

from dogbot import settings

logger = logging.getLogger(__name__)

HASH_SIZE = 16

Fingerprint = tuple[int, tuple[int, int, int]]

# Fingerprints of the pictures on disk, so each one is only decoded once.
_cache: dict[tuple[str, int, int], Fingerprint] = {}


def fingerprint(img: Image.Image) -> Fingerprint:
    small = img.convert("RGB")
    gradient = small.convert("L").resize((HASH_SIZE + 1, HASH_SIZE), Image.Resampling.BOX)
    pixels = gradient.tobytes()
    bits = 0
    for row in range(HASH_SIZE):
        for col in range(HASH_SIZE):
            bits = (bits << 1) | (pixels[row * (HASH_SIZE + 1) + col] > pixels[row * (HASH_SIZE + 1) + col + 1])
    red, green, blue = small.resize((1, 1), Image.Resampling.BOX).tobytes()
    return bits, (red, green, blue)


def is_same_picture(a: Fingerprint, b: Fingerprint) -> bool:
    return (
        (a[0] ^ b[0]).bit_count() <= settings.DUPLICATE_MAX_DISTANCE
        and all(abs(x - y) <= settings.DUPLICATE_MAX_COLOR_GAP for x, y in zip(a[1], b[1], strict=True))
    )


def _stored_fingerprint(path: Path) -> Fingerprint | None:
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key not in _cache:
        try:
            with Image.open(path) as img:
                img.draft("RGB", (256, 256))  # a JPEG is decoded at a reduced size, which is much faster
                _cache[key] = fingerprint(ImageOps.exif_transpose(img))
        except Exception:
            logger.warning("Cannot fingerprint %s, ignored for the duplicate check", path.name)
            return None
    return _cache[key]


def find_duplicate(img: Image.Image) -> str | None:
    """The name of the stored picture (normal or secret) that `img` duplicates, if any."""
    wanted = fingerprint(img)
    for folder in (settings.PICTURES_DIR, settings.SECRET_PICTURES_DIR):
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.name.startswith("."):
                continue
            stored = _stored_fingerprint(path)
            if stored is not None and is_same_picture(wanted, stored):
                return path.name if folder == settings.PICTURES_DIR else f"secret/{path.name}"
    return None
