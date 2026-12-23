from datetime import date

import pytest

import dogbot.bot.loops as loops
from dogbot import settings
from tests.conftest import FakeChannel, image_bytes, run


@pytest.fixture
def channel(monkeypatch):
    fake = FakeChannel()
    monkeypatch.setattr(loops.bot, "get_channel", lambda _id: fake)
    monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", 111)
    monkeypatch.setattr(settings, "DISCORD_GAMENIGHT_CHANNEL", 222)
    return fake


class TestDailyPicture:
    @pytest.fixture
    def stocked(self, folders):
        folders["secret"].mkdir(parents=True)
        (folders["pictures"] / "rex.jpg").write_bytes(image_bytes("JPEG"))
        (folders["secret"] / "ghost.jpg").write_bytes(image_bytes("JPEG"))
        return folders

    def test_the_picture_is_posted(self, channel, stocked, monkeypatch):
        monkeypatch.setattr("dogbot.images.picker.roll", lambda: 1)
        run(loops.daily_pistouche.coro())
        content, file = channel.sent[0]
        assert content == ""
        assert file.filename == "rex.jpg"

    def test_a_secret_pull_is_announced(self, channel, stocked, monkeypatch):
        monkeypatch.setattr("dogbot.images.picker.roll", lambda: settings.ROLL_MAX)
        run(loops.daily_pistouche.coro())
        content, file = channel.sent[0]
        assert content == settings.SECRET_MESSAGE
        assert file.filename == "ghost.jpg"

    def test_nothing_is_posted_without_pictures(self, channel, folders):
        run(loops.daily_pistouche.coro())
        assert channel.sent == []

    def test_nothing_is_posted_without_channel(self, stocked, monkeypatch):
        monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", None)
        run(loops.daily_pistouche.coro())  # must not raise

    def test_a_send_failure_does_not_crash_the_loop(self, stocked, monkeypatch):
        monkeypatch.setattr(loops.bot, "get_channel", lambda _id: FakeChannel(fail=True))
        monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", 111)
        run(loops.daily_pistouche.coro())  # must not raise


class TestGamenight:
    @pytest.fixture(autouse=True)
    def sheet_id(self, monkeypatch):
        monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", "sheet")

    def test_the_next_game_night_is_announced(self, channel, monkeypatch):
        monkeypatch.setattr(loops, "fetch_next_gamenight", lambda sheet_id: "21/03/2026")
        run(loops.gamenight_tracker.coro())
        assert channel.sent == [("Prochaine soirée gaming le 21/03/2026", None)]

    def test_tonight_pings_everyone(self, channel, monkeypatch):
        today = date.today().strftime("%d/%m/%Y")
        monkeypatch.setattr(loops, "fetch_next_gamenight", lambda sheet_id: today)
        run(loops.gamenight_tracker.coro())
        assert channel.sent[0][0].startswith("@everyone")

    def test_the_sheet_id_is_passed_to_the_fetch(self, channel, monkeypatch):
        seen = []
        monkeypatch.setattr(loops, "fetch_next_gamenight", lambda sheet_id: seen.append(sheet_id) or "Aucune pour l'instant")
        run(loops.gamenight_tracker.coro())
        assert seen == ["sheet"]

    def test_a_failing_sheet_posts_nothing(self, channel, monkeypatch):
        def broken(sheet_id):
            raise RuntimeError("drive is down")

        monkeypatch.setattr(loops, "fetch_next_gamenight", broken)
        run(loops.gamenight_tracker.coro())
        assert channel.sent == []

    def test_an_empty_cell_posts_nothing(self, channel, monkeypatch):
        monkeypatch.setattr(loops, "fetch_next_gamenight", lambda sheet_id: None)
        run(loops.gamenight_tracker.coro())
        assert channel.sent == []

    def test_a_missing_sheet_id_posts_nothing(self, channel, monkeypatch):
        monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", None)
        run(loops.gamenight_tracker.coro())
        assert channel.sent == []

    def test_a_send_failure_does_not_crash_the_loop(self, monkeypatch):
        monkeypatch.setattr(loops.bot, "get_channel", lambda _id: FakeChannel(fail=True))
        monkeypatch.setattr(settings, "DISCORD_GAMENIGHT_CHANNEL", 222)
        monkeypatch.setattr(loops, "fetch_next_gamenight", lambda sheet_id: "21/03/2026")
        run(loops.gamenight_tracker.coro())  # must not raise
