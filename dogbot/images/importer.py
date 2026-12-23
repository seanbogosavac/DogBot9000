"""Turn the pictures dropped in the input folders into JPEGs served by the bot."""
import logging
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from dogbot import settings

logger = logging.getLogger(__name__)


def enable_heic_support() -> bool:
    """Register the optional HEIC reader; returns whether it is available."""
    try:
        import pillow_heif
    except ImportError:
        logger.warning("pillow-heif not installed, HEIC images won't be supported")
        return False
    pillow_heif.register_heif_opener()
    return True


def process_image_folder(src_folder: Path, dest_folder: Path) -> None:
    """Convert every picture of `src_folder` to a JPEG in `dest_folder`.

    A source file is removed once handled: converted, already present in the destination,
    or rejected because it is not an image. A file that fails otherwise is left in place.
    """
    if not src_folder.is_dir():
        logger.warning("Input folder missing or invalid: %s", src_folder)
        return
    dest_folder.mkdir(parents=True, exist_ok=True)

    for src_path in sorted(src_folder.iterdir()):
        if not src_path.is_file():
            continue

        try:
            with Image.open(src_path) as img:
                img.verify()

            dest_path = dest_folder / f"{src_path.stem}.jpg"
            if dest_path.exists():
                logger.info("Skipping %s: destination already exists.", src_path.name)
                src_path.unlink()
                continue

            with Image.open(src_path) as img:
                converted = ImageOps.exif_transpose(img).convert("RGB")
                converted.save(dest_path, "JPEG", quality=settings.JPEG_QUALITY)

            src_path.unlink()
            logger.info("Processed and moved image: %s -> %s", src_path.name, dest_path)

        except UnidentifiedImageError:
            logger.warning("Rejected non-image file: %s", src_path.name)
            src_path.unlink()

        except Exception as e:
            logger.error("Failed processing %s: %s", src_path.name, e)


def import_all_images() -> None:
    logger.info("Starting image import process")
    process_image_folder(settings.PICTURES_INPUT_FOLDER, settings.PICTURES_DIR)
    process_image_folder(settings.SECRET_PICTURES_INPUT_FOLDER, settings.SECRET_PICTURES_DIR)
    logger.info("Image import process completed")
