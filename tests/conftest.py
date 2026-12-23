import asyncio
import io

import pytest
from PIL import Image

from dogbot import settings


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail loudly instead of reaching the real network from a test."""
    import requests

    def blocked(*args, **kwargs):
        raise AssertionError("tests must not perform HTTP requests")

    monkeypatch.setattr(requests.Session, "request", blocked)


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """Point every picture folder of the settings at an empty temporary tree."""
    pictures = tmp_path / "pic"
    paths = {
        "pictures": pictures,
        "secret": pictures / "secret",
        "input": tmp_path / "input",
        "secret_input": tmp_path / "input" / "secret",
    }
    monkeypatch.setattr(settings, "PICTURES_DIR", paths["pictures"])
    monkeypatch.setattr(settings, "SECRET_PICTURES_DIR", paths["secret"])
    monkeypatch.setattr(settings, "PICTURES_INPUT_FOLDER", paths["input"])
    monkeypatch.setattr(settings, "SECRET_PICTURES_INPUT_FOLDER", paths["secret_input"])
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


class FakeChannel:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    async def send(self, content=None, **kwargs):
        if self.fail:
            raise RuntimeError("discord is down")
        self.sent.append((content, kwargs.get("file")))
