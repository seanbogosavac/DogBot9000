"""Turn uploaded files into JPEGs served by the bot.

An upload can be a picture (any format Pillow reads, HEIC included), a short video (an iPhone
live photo: only one frame is kept) or a zip archive of those. Anything else is rejected.
"""
import json
import logging
import os
import re
import subprocess
import tempfile
import threading
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from dogbot import settings
from dogbot.images import duplicates

logger = logging.getLogger(__name__)

ADDED = "added"
SKIPPED = "skipped"
REJECTED = "rejected"
FAILED = "failed"

# One import at a time: two uploads of the same name must not race on the destination check.
_import_lock = threading.Lock()

_UNSAFE_NAME_CHARS = re.compile(r"[^\w .()+-]")


@dataclass(frozen=True)
class ImportResult:
    name: str
    status: str
    detail: str = ""


def enable_heic_support() -> bool:
    """Register the optional HEIC reader; returns whether it is available."""
    try:
        import pillow_heif
    except ImportError:
        logger.warning("pillow-heif not installed, HEIC images won't be supported")
        return False
    pillow_heif.register_heif_opener()
    return True


def safe_stem(filename: str) -> str:
    """A file name stem that is safe to use on disk, whatever the client sent."""
    stem = Path(filename.replace("\\", "/")).stem
    stem = _UNSAFE_NAME_CHARS.sub("_", stem).strip(" .")
    return stem[:100] or "picture"


def import_upload(path: Path, original_name: str, dest_folder: Path) -> list[ImportResult]:
    """Import an uploaded file (picture, live photo video or zip); the source file is left untouched."""
    with _import_lock:
        dest_folder.mkdir(parents=True, exist_ok=True)
        if Path(original_name).suffix.lower() == ".zip":
            return _import_zip(path, dest_folder)
        return [_import_file(path, original_name, dest_folder)]


def _import_file(path: Path, original_name: str, dest_folder: Path) -> ImportResult:
    stem = safe_stem(original_name)
    try:
        try:
            with Image.open(path) as img:
                img.verify()
        except UnidentifiedImageError:
            return _import_video(path, original_name, stem, dest_folder)

        with Image.open(path) as img:
            return _store_picture(img, original_name, stem, dest_folder)

    except Exception as e:
        logger.exception("Failed processing %s", original_name)
        return ImportResult(original_name, FAILED, str(e) or type(e).__name__)


def _store_picture(img: Image.Image, original_name: str, stem: str, dest_folder: Path, note: str = "") -> ImportResult:
    """Save a picture as a JPEG of the folder unless the name is taken or the bot already has it."""
    dest_path = dest_folder / f"{stem}.jpg"
    if dest_path.exists():
        logger.info("Skipping %s: destination already exists.", original_name)
        return ImportResult(original_name, SKIPPED, "a picture with this name already exists")

    converted = ImageOps.exif_transpose(img).convert("RGB")
    twin = duplicates.find_duplicate(converted)
    if twin is not None:
        logger.info("Skipping %s: duplicate of %s.", original_name, twin)
        return ImportResult(original_name, SKIPPED, f"duplicate of {twin}")

    resized = _save_jpeg(converted, dest_path)
    logger.info("Imported image: %s -> %s", original_name, dest_path)
    notes = [note] if note else []
    if resized:
        notes.append("downsized to fit Discord's 10 MB limit")
    return ImportResult(original_name, ADDED, ", ".join(notes))


def _save_jpeg(converted: Image.Image, dest_path: Path) -> bool:
    """Save the picture as a JPEG under the Discord size limit; returns whether it had to be downsized."""
    # Written under a hidden name then renamed: the daily pick must never see a partial file.
    partial = dest_path.with_name(f".{dest_path.name}.part")
    resized = False
    try:
        converted.save(partial, "JPEG", quality=settings.JPEG_QUALITY)
        while (size := partial.stat().st_size) > settings.MAX_PICTURE_BYTES:
            # The file size follows the pixel count: aim a little under the limit, at most halving each time
            factor = max(0.5, 0.9 * (settings.MAX_PICTURE_BYTES / size) ** 0.5)
            converted = converted.resize(
                (max(1, int(converted.width * factor)), max(1, int(converted.height * factor))),
                Image.Resampling.LANCZOS,
            )
            converted.save(partial, "JPEG", quality=settings.JPEG_QUALITY)
            resized = True
        os.replace(partial, dest_path)
    finally:
        partial.unlink(missing_ok=True)
    return resized


def _import_video(path: Path, original_name: str, stem: str, dest_folder: Path) -> ImportResult:
    """Keep one frame of a live photo; real videos and non-media files are rejected."""
    duration = _video_duration(path)
    if duration is None:
        logger.warning("Rejected non-image file: %s", original_name)
        return ImportResult(original_name, REJECTED, "not a picture")
    if duration > settings.LIVE_PHOTO_MAX_SECONDS:
        logger.warning("Rejected video of %.1fs: %s", duration, original_name)
        return ImportResult(original_name, REJECTED, f"video too long ({duration:.0f}s): only live photos are accepted")

    if (dest_folder / f"{stem}.jpg").exists():
        logger.info("Skipping %s: destination already exists.", original_name)
        return ImportResult(original_name, SKIPPED, "a picture with this name already exists")

    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.png"
        _extract_frame(path, frame, duration / 2)
        with Image.open(frame) as img:
            return _store_picture(img, original_name, stem, dest_folder, note="live photo: one frame kept")


def _video_duration(path: Path) -> float | None:
    """Duration in seconds, or None when the file is not a video (or ffprobe is unavailable)."""
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type:format=duration",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30, check=True,
        )
        data = json.loads(probe.stdout)
        if not data.get("streams"):
            return None
        return float(data["format"]["duration"])
    except FileNotFoundError:
        logger.warning("ffprobe not installed, live photos won't be supported")
    except (subprocess.SubprocessError, ValueError, KeyError):
        pass
    return None


def _extract_frame(video: Path, frame: Path, at_seconds: float) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{at_seconds:.3f}", "-i", str(video), "-frames:v", "1", str(frame)],
        capture_output=True, timeout=60, check=True,
    )
    if not frame.exists():
        raise RuntimeError("no frame could be extracted from the video")


def _import_zip(path: Path, dest_folder: Path) -> list[ImportResult]:
    results: list[ImportResult] = []
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        return [ImportResult(path.name, REJECTED, "not a valid zip file")]

    with archive, tempfile.TemporaryDirectory() as tmp:
        members = [m for m in archive.infolist() if _is_archive_picture_candidate(m)]
        if len(members) > settings.ZIP_MAX_FILES:
            return [ImportResult(path.name, REJECTED, f"too many files in the zip (max {settings.ZIP_MAX_FILES})")]
        if sum(m.file_size for m in members) > settings.ZIP_MAX_UNCOMPRESSED_MB * 1024 * 1024:
            limit = settings.ZIP_MAX_UNCOMPRESSED_MB
            return [ImportResult(path.name, REJECTED, f"zip too large once extracted (max {limit} MB)")]

        # A live photo's video shares its name with the picture: import the picture first so the
        # video is then skipped as a duplicate.
        members.sort(key=lambda m: (Path(m.filename).suffix.lower() in settings.VIDEO_EXTENSIONS, m.filename))

        for member in members:
            name = Path(member.filename).name
            extracted = Path(tmp) / "member"
            try:
                _extract_member(archive, member, extracted)
                results.append(_import_file(extracted, name, dest_folder))
            except Exception as e:
                logger.exception("Failed extracting %s", member.filename)
                results.append(ImportResult(name, FAILED, str(e) or type(e).__name__))
            finally:
                extracted.unlink(missing_ok=True)

    if not results:
        results.append(ImportResult(path.name, REJECTED, "the zip contains no files"))
    return results


def _is_archive_picture_candidate(member: zipfile.ZipInfo) -> bool:
    """Real files only: skip folders, macOS resource forks and hidden files."""
    if member.is_dir():
        return False
    parts = Path(member.filename.replace("\\", "/")).parts
    return not any(part.startswith((".", "__MACOSX")) for part in parts)


def _extract_member(archive: zipfile.ZipFile, member: zipfile.ZipInfo, target: Path) -> None:
    """Copy a member to `target`, enforcing the size announced by the archive (zip bomb guard)."""
    copied = 0
    with archive.open(member) as src, open(target, "wb") as dst:
        while chunk := src.read(1024 * 1024):
            copied += len(chunk)
            if copied > member.file_size:
                raise ValueError("file larger than announced by the zip")
            dst.write(chunk)
