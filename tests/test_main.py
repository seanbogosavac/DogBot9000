import pytest

from dogbot import __main__ as entry
from dogbot import settings


def test_version_flag_prints_the_version(capsys, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "2.0.0")
    monkeypatch.setenv("APP_COMMIT", "abcdef123456")
    with pytest.raises(SystemExit) as exit_info:
        entry.main(["--version"])
    assert exit_info.value.code == 0
    assert "dogbot 2.0.0 (abcdef1)" in capsys.readouterr().out


def test_an_invalid_configuration_stops_the_bot(monkeypatch):
    monkeypatch.setattr(entry, "setup_logging", lambda: None)
    monkeypatch.setattr(entry.startup, "validate_settings", lambda: ["boom"])
    monkeypatch.setattr(entry.bot, "run", lambda *a, **k: pytest.fail("the bot must not start"))
    with pytest.raises(SystemExit) as exit_info:
        entry.main([])
    assert exit_info.value.code == 1


def test_a_valid_configuration_starts_the_bot_with_the_token(monkeypatch):
    started = []
    monkeypatch.setattr(entry, "setup_logging", lambda: None)
    monkeypatch.setattr(entry.startup, "validate_settings", lambda: [])
    monkeypatch.setattr(entry.startup, "warn_about_optional_settings", lambda: None)
    monkeypatch.setattr(entry, "enable_heic_support", lambda: True)
    monkeypatch.setattr(settings, "DISCORD_TOKEN", "secret-token")
    monkeypatch.setattr(entry.bot, "run", lambda token, **kwargs: started.append(token))
    entry.main([])
    assert started == ["secret-token"]
