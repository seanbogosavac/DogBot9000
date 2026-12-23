import pytest

import dogbot.bot.bot_instance as instance
import dogbot.bot.bot_runner as runner
from tests.conftest import run


def test_on_ready_starts_the_loops_once(monkeypatch):
    events = []
    state = {"running": False}

    def start_picture_loop():
        state["running"] = True
        events.append("pictures-loop")

    async def catch_up():
        events.append("catch-up")

    monkeypatch.setattr(runner.daily_pistouche, "is_running", lambda: state["running"])
    monkeypatch.setattr(runner.daily_pistouche, "start", start_picture_loop)
    monkeypatch.setattr(runner.gamenight_tracker, "start", lambda: events.append("gamenight-loop"))
    monkeypatch.setattr(runner, "catch_up_missed_posts", catch_up)

    run(runner.on_ready())
    run(runner.on_ready())  # a reconnection must not start everything again

    assert events == ["pictures-loop", "gamenight-loop", "catch-up"]


def test_the_bot_only_asks_for_the_guilds_intent():
    enabled = {name for name, value in instance.bot.intents if value}
    assert enabled == {"guilds"}


class FakeRunner:
    def __init__(self, fail=False):
        self.fail = fail
        self.cleaned = False

    async def cleanup(self):
        self.cleaned = True
        if self.fail:
            raise RuntimeError("boom")


def test_the_web_page_is_started_before_the_bot_connects(monkeypatch):
    web_runner = FakeRunner()

    async def fake_start():
        return web_runner

    monkeypatch.setattr(instance, "start_web_server", fake_start)
    bot = instance.DogBot(intents=instance.bot.intents)
    run(bot.setup_hook())
    assert bot.web_runner is web_runner


@pytest.mark.parametrize("fail", [False, True])
def test_the_web_page_is_stopped_when_the_bot_closes(fail):
    bot = instance.DogBot(intents=instance.bot.intents)
    bot.web_runner = FakeRunner(fail=fail)
    run(bot.close())  # a failing cleanup must not prevent the bot from closing
    assert bot.web_runner.cleaned
    assert bot.is_closed()


def test_closing_works_without_a_web_page():
    bot = instance.DogBot(intents=instance.bot.intents)
    run(bot.close())
    assert bot.is_closed()
