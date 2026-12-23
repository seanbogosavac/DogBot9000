import importlib
from pathlib import Path

import pytest

from dogbot import settings


@pytest.fixture
def reload_settings(monkeypatch):
    yield lambda: importlib.reload(settings)
    monkeypatch.undo()
    importlib.reload(settings)


def test_channel_ids_are_parsed_as_integers(monkeypatch, reload_settings):
    monkeypatch.setenv("DISCORD_PIC_CHANNEL", " 123456789 ")
    monkeypatch.setenv("DISCORD_GAMENIGHT_CHANNEL", "987")
    reloaded = reload_settings()
    assert reloaded.DISCORD_PIC_CHANNEL == 123456789
    assert reloaded.DISCORD_GAMENIGHT_CHANNEL == 987


@pytest.mark.parametrize("raw", ["", "abc", "12ab", "-5"])
def test_an_invalid_channel_id_is_none(monkeypatch, reload_settings, raw):
    monkeypatch.setenv("DISCORD_PIC_CHANNEL", raw)
    assert reload_settings().DISCORD_PIC_CHANNEL is None


def test_folders_default_to_the_project_folders(monkeypatch, reload_settings):
    monkeypatch.delenv("PICTURES_DIR", raising=False)
    reloaded = reload_settings()
    assert reloaded.PICTURES_DIR == reloaded.PROJECT_ROOT / "pic"
    assert reloaded.SECRET_PICTURES_DIR == reloaded.PROJECT_ROOT / "pic" / "secret"


def test_folders_can_be_overridden(monkeypatch, reload_settings, tmp_path):
    monkeypatch.setenv("PICTURES_DIR", str(tmp_path / "dogs"))
    reloaded = reload_settings()
    assert reloaded.PICTURES_DIR == Path(tmp_path / "dogs").resolve()
    assert reloaded.SECRET_PICTURES_DIR == Path(tmp_path / "dogs").resolve() / "secret"
