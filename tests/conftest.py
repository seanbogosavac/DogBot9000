import asyncio
import io
import random
import socket

import pytest
from PIL import Image

from dogbot import settings


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly instead of reaching the real network from a test (local test servers are fine)."""
    real_connect = socket.socket.connect

    def local_only(self, address):
        host = address[0] if isinstance(address, tuple) else None
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError(f"tests must not use the network (tried to reach {address})")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    """Point every picture folder of the settings at an empty temporary tree."""
    pictures = tmp_path / "pic"
    paths = {
        "pictures": pictures,
        "secret": pictures / "secret",
        "thumbnails": tmp_path / "thumbnails",
    }
    monkeypatch.setattr(settings, "PICTURES_DIR", paths["pictures"])
    monkeypatch.setattr(settings, "SECRET_PICTURES_DIR", paths["secret"])
    monkeypatch.setattr(settings, "THUMBNAILS_DIR", paths["thumbnails"])
    return paths


def image_bytes(fmt="PNG", size=(4, 2), color=(200, 30, 30), exif_orientation=None) -> bytes:
    img = Image.new("RGB", size, color)
    buffer = io.BytesIO()
    kwargs = {}
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        kwargs["exif"] = exif
    img.save(buffer, fmt, **kwargs)
    return buffer.getvalue()


def noise_image(seed: int, size=(64, 64)) -> Image.Image:
    """A random picture: two different seeds never look alike."""
    rng = random.Random(seed)
    img = Image.new("RGB", size)
    img.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(size[0] * size[1])])
    return img


def photo_image(seed: int, size=(200, 200)) -> Image.Image:
    """Smooth random blobs, like a photo: they survive resizing and re-encoding (pixel noise does not)."""
    return noise_image(seed, size=(8, 8)).resize(size, Image.Resampling.BICUBIC)


def noise_bytes(seed: int, fmt="PNG", size=(64, 64)) -> bytes:
    buffer = io.BytesIO()
    noise_image(seed, size).save(buffer, fmt)
    return buffer.getvalue()


class FakeChannel:
    """`fail` refuses every message; `fail_files` refuses that many messages carrying a file."""

    def __init__(self, fail=False, fail_files=0):
        self.sent = []
        self.fail = fail
        self.fail_files = fail_files

    async def send(self, content=None, **kwargs):
        if self.fail:
            raise RuntimeError("discord is down")
        if kwargs.get("file") is not None and self.fail_files > 0:
            self.fail_files -= 1
            raise RuntimeError("file too large")
        self.sent.append((content, kwargs.get("file")))
