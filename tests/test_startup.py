import logging

import pytest

from dogbot import settings, startup


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setattr(settings, "DISCORD_TOKEN", "token")


def test_missing_folders_are_created(folders):
    assert startup.validate_settings() == []
    for folder in folders.values():
        assert folder.is_dir()


def test_a_missing_token_is_reported(folders, monkeypatch):
    monkeypatch.setattr(settings, "DISCORD_TOKEN", None)
    assert startup.validate_settings() == ["DISCORD_TOKEN is not set"]


def test_an_input_folder_cannot_be_a_destination_folder(folders, monkeypatch):
    monkeypatch.setattr(settings, "PICTURES_INPUT_FOLDER", folders["pictures"])
    monkeypatch.setattr(settings, "SECRET_PICTURES_INPUT_FOLDER", folders["secret"])
    errors = startup.validate_settings()
    assert len(errors) == 2
    assert "PICTURES_INPUT_FOLDER must not point to a destination folder" in errors[0]
    assert "SECRET_PICTURES_INPUT_FOLDER must not point to a destination folder" in errors[1]


def test_a_folder_that_is_a_file_is_reported(folders):
    folders["input"].write_text("not a folder")
    errors = startup.validate_settings()
    assert any("Cannot create folder" in error for error in errors)


def test_missing_optional_settings_are_logged(monkeypatch, caplog):
    monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", None)
    monkeypatch.setattr(settings, "DISCORD_GAMENIGHT_CHANNEL", None)
    monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", None)
    with caplog.at_level(logging.ERROR):
        startup.warn_about_optional_settings()
    assert len(caplog.records) == 3


def test_nothing_is_logged_when_the_optional_settings_are_set(monkeypatch, caplog):
    monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", 1)
    monkeypatch.setattr(settings, "DISCORD_GAMENIGHT_CHANNEL", 2)
    monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", "sheet")
    with caplog.at_level(logging.ERROR):
        startup.warn_about_optional_settings()
    assert caplog.records == []
