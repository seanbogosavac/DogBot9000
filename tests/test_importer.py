import io
import shutil
import subprocess
import zipfile

import pytest
from PIL import Image

from dogbot import settings
from dogbot.images import importer
from dogbot.images.importer import ADDED, FAILED, REJECTED, SKIPPED
from tests.conftest import image_bytes, noise_bytes, noise_image, photo_image

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed"
)


def upload(tmp_path, folders, name, data):
    source = tmp_path / "upload.bin"
    source.write_bytes(data)
    return importer.import_upload(source, name, folders["pictures"])


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def make_video(path, seconds):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=red:s=64x48:d={seconds}:r=10",
         "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


def test_a_picture_is_converted_to_jpeg(tmp_path, folders):
    [result] = upload(tmp_path, folders, "rex.png", image_bytes("PNG"))

    assert (result.name, result.status) == ("rex.png", ADDED)
    with Image.open(folders["pictures"] / "rex.jpg") as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"


def test_the_exif_orientation_is_applied(tmp_path, folders):
    # Orientation 6: the stored 4x2 picture has to be rotated into a 2x4 one
    upload(tmp_path, folders, "rex.jpg", image_bytes("JPEG", size=(4, 2), exif_orientation=6))

    with Image.open(folders["pictures"] / "rex.jpg") as img:
        assert img.size == (2, 4)


def test_a_picture_that_already_exists_is_not_overwritten(tmp_path, folders):
    folders["pictures"].mkdir()
    existing = folders["pictures"] / "rex.jpg"
    existing.write_bytes(b"original")

    [result] = upload(tmp_path, folders, "rex.png", image_bytes("PNG"))

    assert result.status == SKIPPED
    assert existing.read_bytes() == b"original"


def test_a_non_image_file_is_rejected(tmp_path, folders):
    [result] = upload(tmp_path, folders, "notes.txt", b"not a picture")

    assert result.status == REJECTED
    assert list(folders["pictures"].iterdir()) == []


def test_the_file_name_cannot_escape_the_destination_folder(tmp_path, folders):
    upload(tmp_path, folders, "../../evil name?.png", image_bytes("PNG"))

    assert [path.name for path in folders["pictures"].iterdir()] == ["evil name_.jpg"]
    assert not (tmp_path / "evil name_.jpg").exists()


def test_a_failing_save_reports_the_failure_and_leaves_no_partial_file(tmp_path, folders, monkeypatch):
    def broken_save(self, fp, *args, **kwargs):
        raise OSError("disk full")

    data = image_bytes("PNG")
    monkeypatch.setattr(Image.Image, "save", broken_save)

    [result] = upload(tmp_path, folders, "rex.png", data)

    assert (result.status, result.detail) == (FAILED, "disk full")
    assert list(folders["pictures"].iterdir()) == []


def test_a_zip_imports_every_picture_even_in_subfolders(tmp_path, folders):
    data = zip_bytes({"a.png": noise_bytes(1), "holiday/b.png": noise_bytes(2)})

    results = upload(tmp_path, folders, "batch.zip", data)

    assert sorted((r.name, r.status) for r in results) == [("a.png", ADDED), ("b.png", ADDED)]
    assert sorted(path.name for path in folders["pictures"].iterdir()) == ["a.jpg", "b.jpg"]


def test_a_zip_ignores_hidden_files_and_reports_the_junk(tmp_path, folders):
    data = zip_bytes({
        "a.png": image_bytes("PNG"),
        "__MACOSX/._a.png": b"resource fork",
        ".DS_Store": b"junk",
        "readme.txt": b"hello",
    })

    results = upload(tmp_path, folders, "batch.zip", data)

    assert sorted((r.name, r.status) for r in results) == [("a.png", ADDED), ("readme.txt", REJECTED)]


def test_a_zip_with_too_many_files_is_rejected(tmp_path, folders, monkeypatch):
    monkeypatch.setattr(settings, "ZIP_MAX_FILES", 1)
    data = zip_bytes({"a.png": image_bytes("PNG"), "b.png": image_bytes("PNG")})

    [result] = upload(tmp_path, folders, "batch.zip", data)

    assert result.status == REJECTED
    assert list(folders["pictures"].iterdir()) == []


def test_a_zip_too_large_once_extracted_is_rejected(tmp_path, folders, monkeypatch):
    monkeypatch.setattr(settings, "ZIP_MAX_UNCOMPRESSED_MB", 0)

    [result] = upload(tmp_path, folders, "batch.zip", zip_bytes({"a.png": image_bytes("PNG")}))

    assert result.status == REJECTED


def test_an_empty_or_broken_zip_is_rejected(tmp_path, folders):
    assert upload(tmp_path, folders, "empty.zip", zip_bytes({}))[0].status == REJECTED
    assert upload(tmp_path, folders, "broken.zip", b"not a zip")[0].status == REJECTED


def test_a_short_video_keeps_one_frame(tmp_path, folders, monkeypatch):
    frames = []
    monkeypatch.setattr(importer, "_video_duration", lambda path: 2.0)

    def extract(video, frame, at):
        frames.append(at)
        frame.write_bytes(image_bytes("PNG"))

    monkeypatch.setattr(importer, "_extract_frame", extract)

    [result] = upload(tmp_path, folders, "IMG_0001.MOV", b"video")

    assert result.status == ADDED
    assert frames == [1.0]
    assert (folders["pictures"] / "IMG_0001.jpg").exists()


def test_a_long_video_is_rejected(tmp_path, folders, monkeypatch):
    monkeypatch.setattr(importer, "_video_duration", lambda path: 120.0)

    [result] = upload(tmp_path, folders, "movie.mp4", b"video")

    assert result.status == REJECTED
    assert "too long" in result.detail
    assert list(folders["pictures"].iterdir()) == []


def test_a_live_photo_video_is_skipped_in_favour_of_its_picture_in_a_zip(tmp_path, folders, monkeypatch):
    monkeypatch.setattr(importer, "_video_duration", lambda path: 2.0)
    data = zip_bytes({"IMG_1.MOV": b"video", "IMG_1.png": image_bytes("PNG")})

    results = upload(tmp_path, folders, "batch.zip", data)

    assert sorted((r.name, r.status) for r in results) == [("IMG_1.MOV", SKIPPED), ("IMG_1.png", ADDED)]


@needs_ffmpeg
def test_a_real_live_photo_is_converted_with_ffmpeg(tmp_path, folders):
    video = tmp_path / "live.mov"
    make_video(video, 2)

    [result] = upload(tmp_path, folders, "live.mov", video.read_bytes())

    assert result.status == ADDED
    with Image.open(folders["pictures"] / "live.jpg") as img:
        assert img.format == "JPEG"
        assert img.size == (64, 48)


@needs_ffmpeg
def test_a_real_long_video_is_rejected(tmp_path, folders, monkeypatch):
    monkeypatch.setattr(settings, "LIVE_PHOTO_MAX_SECONDS", 1.0)
    video = tmp_path / "long.mp4"
    make_video(video, 3)

    [result] = upload(tmp_path, folders, "long.mp4", video.read_bytes())

    assert result.status == REJECTED


def test_without_ffprobe_a_non_image_is_simply_rejected(tmp_path, folders, monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("ffprobe")

    monkeypatch.setattr(importer.subprocess, "run", missing)

    [result] = upload(tmp_path, folders, "live.mov", b"video")

    assert result.status == REJECTED


def test_heic_support_is_optional(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pillow_heif", None)
    assert importer.enable_heic_support() is False


class TestSizeLimit:
    def test_a_picture_over_the_limit_is_downsized_under_it(self, tmp_path, folders, monkeypatch):
        data = noise_bytes(1, "PNG", size=(600, 600))
        monkeypatch.setattr(settings, "MAX_PICTURE_BYTES", 150_000)

        [result] = upload(tmp_path, folders, "huge.png", data)

        stored = folders["pictures"] / "huge.jpg"
        assert result.status == ADDED
        assert "downsized" in result.detail
        assert 0 < stored.stat().st_size <= 150_000
        with Image.open(stored) as img:
            assert img.width < 600

    def test_a_picture_under_the_limit_keeps_its_size(self, tmp_path, folders):
        [result] = upload(tmp_path, folders, "small.png", noise_bytes(1, "PNG", size=(100, 100)))

        assert result.detail == ""
        with Image.open(folders["pictures"] / "small.jpg") as img:
            assert img.size == (100, 100)

    def test_no_partial_file_is_left_behind(self, tmp_path, folders, monkeypatch):
        monkeypatch.setattr(settings, "MAX_PICTURE_BYTES", 150_000)
        upload(tmp_path, folders, "huge.png", noise_bytes(1, "PNG", size=(600, 600)))
        assert [path.name for path in folders["pictures"].iterdir()] == ["huge.jpg"]


class TestDuplicates:
    def test_the_same_picture_under_another_name_is_skipped(self, tmp_path, folders):
        upload(tmp_path, folders, "rex.png", noise_bytes(1))
        [result] = upload(tmp_path, folders, "copy.png", noise_bytes(1))

        assert (result.status, result.detail) == (SKIPPED, "duplicate of rex.jpg")
        assert [path.name for path in folders["pictures"].iterdir()] == ["rex.jpg"]

    def test_a_different_picture_is_added(self, tmp_path, folders):
        upload(tmp_path, folders, "rex.png", noise_bytes(1))
        [result] = upload(tmp_path, folders, "fido.png", noise_bytes(2))
        assert result.status == ADDED

    def test_the_same_picture_in_another_format_or_size_is_a_duplicate(self, tmp_path, folders):
        original = io.BytesIO()
        photo_image(1).save(original, "PNG")
        upload(tmp_path, folders, "rex.png", original.getvalue())
        buffer = io.BytesIO()
        photo_image(1).resize((120, 120), Image.Resampling.LANCZOS).save(buffer, "JPEG", quality=70)

        [result] = upload(tmp_path, folders, "rex-small.jpg", buffer.getvalue())

        assert result.status == SKIPPED

    def test_a_rotated_copy_is_a_duplicate_once_the_exif_orientation_is_applied(self, tmp_path, folders):
        original = io.BytesIO()
        photo_image(1, size=(200, 100)).save(original, "PNG")
        upload(tmp_path, folders, "rex.png", original.getvalue())
        sideways = photo_image(1, size=(200, 100)).rotate(90, expand=True)  # 100x200
        exif = Image.Exif()
        exif[0x0112] = 6  # the viewer has to rotate it back by 90 degrees
        buffer = io.BytesIO()
        sideways.save(buffer, "JPEG", quality=95, exif=exif)

        [result] = upload(tmp_path, folders, "rex-iphone.jpg", buffer.getvalue())

        assert result.status == SKIPPED

    def test_a_picture_of_the_secret_folder_is_not_added_again_to_the_normal_one(self, tmp_path, folders):
        folders["secret"].mkdir(parents=True)
        noise_image(1).save(folders["secret"] / "ghost.jpg")

        [result] = upload(tmp_path, folders, "ghost.png", noise_bytes(1))

        assert (result.status, result.detail) == (SKIPPED, "duplicate of secret/ghost.jpg")

    def test_flat_pictures_of_different_colours_are_not_duplicates(self, tmp_path, folders):
        upload(tmp_path, folders, "red.png", image_bytes("PNG", size=(64, 64), color=(200, 30, 30)))
        [result] = upload(tmp_path, folders, "blue.png", image_bytes("PNG", size=(64, 64), color=(30, 30, 200)))
        assert result.status == ADDED

    def test_a_batch_is_deduplicated_inside_the_zip_and_against_the_folder(self, tmp_path, folders):
        upload(tmp_path, folders, "old.png", noise_bytes(1))
        data = zip_bytes({f"{name}.png": noise_bytes(seed) for name, seed in [("a", 1), ("b", 2), ("c", 2), ("d", 3)]})

        results = upload(tmp_path, folders, "batch.zip", data)

        statuses = {r.name: r.status for r in results}
        assert statuses == {"a.png": SKIPPED, "b.png": ADDED, "c.png": SKIPPED, "d.png": ADDED}
        assert sorted(path.name for path in folders["pictures"].iterdir()) == ["b.jpg", "d.jpg", "old.jpg"]

    def test_an_unreadable_stored_file_does_not_block_imports(self, tmp_path, folders):
        folders["pictures"].mkdir()
        (folders["pictures"] / "broken.jpg").write_bytes(b"not a picture")
        [result] = upload(tmp_path, folders, "rex.png", noise_bytes(1))
        assert result.status == ADDED

    def test_a_deleted_picture_can_be_uploaded_again(self, tmp_path, folders):
        upload(tmp_path, folders, "rex.png", noise_bytes(1))
        (folders["pictures"] / "rex.jpg").unlink()
        [result] = upload(tmp_path, folders, "rex.png", noise_bytes(1))
        assert result.status == ADDED
