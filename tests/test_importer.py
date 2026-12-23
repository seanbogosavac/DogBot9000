from PIL import Image

from dogbot import settings
from dogbot.images import importer
from tests.conftest import image_bytes


def test_a_picture_is_converted_to_jpeg_and_the_source_removed(folders):
    folders["input"].mkdir()
    source = folders["input"] / "rex.png"
    source.write_bytes(image_bytes("PNG"))

    importer.process_image_folder(folders["input"], folders["pictures"])

    destination = folders["pictures"] / "rex.jpg"
    assert not source.exists()
    with Image.open(destination) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"


def test_the_exif_orientation_is_applied(folders):
    folders["input"].mkdir()
    # Orientation 6: the stored 4x2 picture has to be rotated into a 2x4 one
    (folders["input"] / "rex.jpg").write_bytes(image_bytes("JPEG", size=(4, 2), exif_orientation=6))

    importer.process_image_folder(folders["input"], folders["pictures"])

    with Image.open(folders["pictures"] / "rex.jpg") as img:
        assert img.size == (2, 4)


def test_a_picture_that_already_exists_is_not_overwritten_and_the_source_is_removed(folders):
    folders["input"].mkdir()
    folders["pictures"].mkdir()
    existing = folders["pictures"] / "rex.jpg"
    existing.write_bytes(b"original")
    source = folders["input"] / "rex.png"
    source.write_bytes(image_bytes("PNG"))

    importer.process_image_folder(folders["input"], folders["pictures"])

    assert existing.read_bytes() == b"original"
    assert not source.exists()


def test_a_non_image_file_is_rejected_and_removed(folders):
    folders["input"].mkdir()
    junk = folders["input"] / "notes.txt"
    junk.write_text("not a picture")

    importer.process_image_folder(folders["input"], folders["pictures"])

    assert not junk.exists()
    assert list(folders["pictures"].iterdir()) == []


def test_subfolders_are_left_alone(folders):
    folders["secret_input"].mkdir(parents=True)

    importer.process_image_folder(folders["input"], folders["pictures"])

    assert folders["secret_input"].is_dir()


def test_a_missing_input_folder_is_ignored(folders):
    importer.process_image_folder(folders["input"], folders["pictures"])
    assert not folders["pictures"].exists()


def test_a_failing_picture_is_kept_and_does_not_stop_the_others(folders, monkeypatch):
    folders["input"].mkdir()
    (folders["input"] / "a_broken.png").write_bytes(image_bytes("PNG"))
    (folders["input"] / "b_good.png").write_bytes(image_bytes("PNG"))

    real_save = Image.Image.save

    def flaky_save(self, fp, *args, **kwargs):
        if "a_broken" in str(fp):
            raise OSError("disk full")
        return real_save(self, fp, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", flaky_save)

    importer.process_image_folder(folders["input"], folders["pictures"])

    assert (folders["input"] / "a_broken.png").exists()
    assert (folders["pictures"] / "b_good.jpg").exists()


def test_import_all_images_fills_both_destination_folders(folders):
    folders["secret_input"].mkdir(parents=True)
    (folders["input"] / "rex.png").write_bytes(image_bytes("PNG"))
    (folders["secret_input"] / "ghost.png").write_bytes(image_bytes("PNG"))

    importer.import_all_images()

    assert (settings.PICTURES_DIR / "rex.jpg").exists()
    assert (settings.SECRET_PICTURES_DIR / "ghost.jpg").exists()


def test_heic_support_is_optional(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pillow_heif", None)
    assert importer.enable_heic_support() is False
