import itertools
from datetime import UTC, date, datetime

import pytest

import dogbot.bot.loops as loops
from dogbot import settings, state
from tests.conftest import FakeChannel, noise_bytes, run

PIC_CHANNEL, GAMENIGHT_CHANNEL = 111, 222
DAY = date(2026, 3, 21)


@pytest.fixture
def channels(monkeypatch):
    """The picture channel (also receiving the alerts) and the game night channel."""
    fakes = {PIC_CHANNEL: FakeChannel(), GAMENIGHT_CHANNEL: FakeChannel()}
    monkeypatch.setattr(loops.bot, "get_channel", lambda channel_id: fakes[channel_id])
    monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", PIC_CHANNEL)
    monkeypatch.setattr(settings, "DISCORD_GAMENIGHT_CHANNEL", GAMENIGHT_CHANNEL)
    return fakes


@pytest.fixture
def pictures(channels):
    return channels[PIC_CHANNEL]


@pytest.fixture
def gamenights(channels):
    return channels[GAMENIGHT_CHANNEL]


@pytest.fixture
def clock(monkeypatch):
    """Control the day (and time) the bot believes it is."""
    def set_clock(day=DAY, hour=10, minute=0):
        moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=settings.TIMEZONE)
        monkeypatch.setattr(loops, "now", lambda: moment)
    set_clock()
    return set_clock


class TestDailyPicture:
    @pytest.fixture
    def stocked(self, folders, monkeypatch):
        folders["secret"].mkdir(parents=True)
        (folders["pictures"] / "rex.jpg").write_bytes(noise_bytes(1, "JPEG"))
        (folders["secret"] / "ghost.jpg").write_bytes(noise_bytes(2, "JPEG"))
        monkeypatch.setattr("dogbot.images.picker.roll", lambda: 1)
        return folders

    def test_the_picture_is_posted_and_remembered(self, pictures, stocked, clock):
        run(loops.daily_pistouche.coro())
        content, file = pictures.sent[0]
        assert content == ""
        assert file.filename == "rex.jpg"
        assert state.last_post_date(loops.PICTURE_JOB) == DAY
        assert state.posted_pictures("normal") == ["rex.jpg"]

    def test_a_secret_pull_is_announced(self, pictures, stocked, clock, monkeypatch):
        monkeypatch.setattr("dogbot.images.picker.roll", lambda: settings.ROLL_MAX)
        run(loops.daily_pistouche.coro())
        content, file = pictures.sent[0]
        assert content == settings.SECRET_MESSAGE
        assert file.filename == "ghost.jpg"

    def test_the_picture_is_posted_only_once_a_day(self, pictures, stocked, clock):
        run(loops.daily_pistouche.coro())
        run(loops.daily_pistouche.coro())
        assert len(pictures.sent) == 1

    def test_no_picture_comes_back_before_all_were_posted(self, pictures, stocked, clock):
        (stocked["pictures"] / "fido.jpg").write_bytes(noise_bytes(3, "JPEG"))
        (stocked["pictures"] / "luna.jpg").write_bytes(noise_bytes(4, "JPEG"))
        for day in range(1, 4):
            clock(date(2026, 3, day))
            run(loops.daily_pistouche.coro())
        assert sorted(file.filename for _, file in pictures.sent) == ["fido.jpg", "luna.jpg", "rex.jpg"]

    def test_the_cycle_starts_again_without_repeating_the_last_picture(self, pictures, stocked, clock):
        (stocked["pictures"] / "fido.jpg").write_bytes(noise_bytes(3, "JPEG"))
        for day in range(1, 31):
            clock(date(2026, 3, day))
            run(loops.daily_pistouche.coro())
        names = [file.filename for _, file in pictures.sent]
        assert len(names) == 30
        assert all(a != b for a, b in itertools.pairwise(names))

    def test_a_picture_added_later_is_posted_before_the_cycle_restarts(self, pictures, stocked, clock):
        run(loops.daily_pistouche.coro())
        (stocked["pictures"] / "new.jpg").write_bytes(noise_bytes(5, "JPEG"))
        clock(date(2026, 3, 22))
        run(loops.daily_pistouche.coro())
        assert [file.filename for _, file in pictures.sent] == ["rex.jpg", "new.jpg"]

    def test_an_empty_folder_raises_an_alert(self, pictures, folders, clock):
        run(loops.daily_pistouche.coro())
        assert len(pictures.sent) == 1
        assert pictures.sent[0][0].startswith("⚠️")
        assert state.last_post_date(loops.PICTURE_JOB) is None

    def test_nothing_is_posted_without_channel(self, stocked, clock, monkeypatch):
        monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", None)
        run(loops.daily_pistouche.coro())  # must not raise

    def test_a_picture_that_cannot_be_sent_is_replaced_by_another(self, pictures, stocked, clock):
        (stocked["pictures"] / "fido.jpg").write_bytes(noise_bytes(3, "JPEG"))
        pictures.fail_files = 1
        run(loops.daily_pistouche.coro())
        assert len(pictures.sent) == 1
        assert state.last_post_date(loops.PICTURE_JOB) == DAY
        assert len(state.posted_pictures("normal")) == 1

    def test_when_nothing_can_be_sent_an_alert_is_raised_and_nothing_is_remembered(self, pictures, stocked, clock):
        pictures.fail_files = 99
        run(loops.daily_pistouche.coro())
        assert [content for content, _ in pictures.sent if content.startswith("⚠️")]
        assert state.last_post_date(loops.PICTURE_JOB) is None
        assert state.posted_pictures("normal") == []

    def test_a_dead_channel_does_not_crash_the_loop(self, stocked, clock, monkeypatch):
        monkeypatch.setattr(loops.bot, "get_channel", lambda _id: FakeChannel(fail=True))
        monkeypatch.setattr(settings, "DISCORD_PIC_CHANNEL", PIC_CHANNEL)
        run(loops.daily_pistouche.coro())  # must not raise


class TestGamenight:
    @pytest.fixture(autouse=True)
    def sheet_id(self, monkeypatch, clock):
        monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", "sheet")

    def sheet_says(self, monkeypatch, value):
        async def fetch(sheet_id):
            if isinstance(value, Exception):
                raise value
            return value
        monkeypatch.setattr(loops, "fetch_next_gamenight", fetch)

    def test_the_next_game_night_is_announced_and_remembered(self, gamenights, monkeypatch):
        self.sheet_says(monkeypatch, "28/03/2026")
        run(loops.gamenight_tracker.coro())
        assert gamenights.sent == [("Prochaine soirée gaming le 28/03/2026", None)]
        assert state.last_post_date(loops.GAMENIGHT_JOB) == DAY

    def test_tonight_pings_everyone(self, gamenights, monkeypatch):
        self.sheet_says(monkeypatch, "21/03/2026")
        run(loops.gamenight_tracker.coro())
        assert gamenights.sent[0][0].startswith("@everyone")

    def test_it_is_announced_only_once_a_day(self, gamenights, monkeypatch):
        self.sheet_says(monkeypatch, "28/03/2026")
        run(loops.gamenight_tracker.coro())
        run(loops.gamenight_tracker.coro())
        assert len(gamenights.sent) == 1

    def test_the_sheet_id_is_passed_to_the_fetch(self, gamenights, monkeypatch):
        seen = []

        async def fetch(sheet_id):
            seen.append(sheet_id)
            return "Aucune pour l'instant"

        monkeypatch.setattr(loops, "fetch_next_gamenight", fetch)
        run(loops.gamenight_tracker.coro())
        assert seen == ["sheet"]

    def test_a_failing_sheet_posts_nothing_and_raises_an_alert(self, pictures, gamenights, monkeypatch):
        self.sheet_says(monkeypatch, RuntimeError("drive is down"))
        run(loops.gamenight_tracker.coro())
        assert gamenights.sent == []
        assert pictures.sent[0][0].startswith("⚠️")
        assert state.last_post_date(loops.GAMENIGHT_JOB) is None

    def test_an_empty_cell_posts_nothing_and_raises_an_alert(self, pictures, gamenights, monkeypatch):
        self.sheet_says(monkeypatch, None)
        run(loops.gamenight_tracker.coro())
        assert gamenights.sent == []
        assert pictures.sent[0][0].startswith("⚠️")

    def test_a_missing_sheet_id_posts_nothing(self, gamenights, monkeypatch):
        monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", None)
        run(loops.gamenight_tracker.coro())
        assert gamenights.sent == []

    def test_a_send_failure_raises_an_alert_without_crashing_the_loop(self, channels, monkeypatch):
        channels[GAMENIGHT_CHANNEL].fail = True
        self.sheet_says(monkeypatch, "28/03/2026")
        run(loops.gamenight_tracker.coro())
        assert channels[PIC_CHANNEL].sent[0][0].startswith("⚠️")
        assert state.last_post_date(loops.GAMENIGHT_JOB) is None


class TestCatchUp:
    @pytest.fixture(autouse=True)
    def everything_works(self, channels, folders, monkeypatch):
        folders["pictures"].mkdir()
        (folders["pictures"] / "rex.jpg").write_bytes(noise_bytes(1, "JPEG"))
        monkeypatch.setattr("dogbot.images.picker.roll", lambda: 1)
        monkeypatch.setattr(settings, "GAMENIGHT_SHEET_ID", "sheet")

        async def fetch(sheet_id):
            return "28/03/2026"

        monkeypatch.setattr(loops, "fetch_next_gamenight", fetch)

    def posted_yesterday(self):
        state.record_post(loops.PICTURE_JOB, date(2026, 3, 20))
        state.record_post(loops.GAMENIGHT_JOB, date(2026, 3, 20))

    def test_the_missed_posts_are_made_up_after_the_scheduled_time(self, pictures, gamenights, clock):
        self.posted_yesterday()
        clock(hour=14)
        run(loops.catch_up_missed_posts())
        assert len(pictures.sent) == 1
        assert len(gamenights.sent) == 1

    def test_nothing_is_made_up_before_the_scheduled_time(self, pictures, gamenights, clock):
        self.posted_yesterday()
        clock(hour=9, minute=59)
        run(loops.catch_up_missed_posts())
        assert pictures.sent == [] and gamenights.sent == []

    def test_a_fresh_install_does_not_post_on_its_own(self, pictures, gamenights, clock):
        clock(hour=14)
        run(loops.catch_up_missed_posts())
        assert pictures.sent == [] and gamenights.sent == []

    def test_nothing_is_posted_twice(self, pictures, gamenights, clock):
        state.record_post(loops.PICTURE_JOB, DAY)
        state.record_post(loops.GAMENIGHT_JOB, DAY)
        clock(hour=14)
        run(loops.catch_up_missed_posts())
        assert pictures.sent == [] and gamenights.sent == []

    def test_only_the_missed_post_is_made_up(self, pictures, gamenights, clock):
        state.record_post(loops.PICTURE_JOB, DAY)
        state.record_post(loops.GAMENIGHT_JOB, date(2026, 3, 20))
        clock(hour=14)
        run(loops.catch_up_missed_posts())
        assert pictures.sent == []
        assert len(gamenights.sent) == 1


def test_both_posts_are_scheduled_at_10_in_paris_all_year_long():
    def next_run(loop, now):
        return loop._get_next_sleep_time(now).astimezone(UTC)

    for loop in (loops.daily_pistouche, loops.gamenight_tracker):
        winter = next_run(loop, datetime(2026, 1, 15, 5, 0, tzinfo=UTC))
        summer = next_run(loop, datetime(2026, 7, 15, 5, 0, tzinfo=UTC))
        assert (winter.hour, summer.hour) == (9, 8)  # 10:00 at UTC+1, then at UTC+2
        # the day the clocks change (last Sunday of March): the run of that evening is already in summer time
        after_change = next_run(loop, datetime(2026, 3, 29, 5, 0, tzinfo=UTC))
        assert after_change == datetime(2026, 3, 29, 8, 0, tzinfo=UTC)
