import io
import shutil
import subprocess
import zipfile

import pytest
from PIL import Image

from dogbot import settings
from dogbot.images import importer
from dogbot.images.importer import ADDED, FAILED, REJECTED, SKIPPED
from tests.conftest import image_bytes

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")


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
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=red:s=64x48:d={seconds}:r=10", "-pix_fmt", "yuv420p", str(path)],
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
    data = zip_bytes({"a.png": image_bytes("PNG"), "holiday/b.png": image_bytes("PNG")})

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
    monkeypatch.setattr(importer, "_extract_frame", lambda video, frame, at: (frames.append(at), frame.write_bytes(image_bytes("PNG"))))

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
