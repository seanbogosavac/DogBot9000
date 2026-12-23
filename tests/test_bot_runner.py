import dogbot.bot.bot_runner as runner
from tests.conftest import run


def test_on_ready_starts_the_loops_once(monkeypatch):
    events = []
    state = {"running": False}

    def start_picture_loop():
        state["running"] = True
        events.append("pictures-loop")

    monkeypatch.setattr(runner.daily_pistouche, "is_running", lambda: state["running"])
    monkeypatch.setattr(runner.daily_pistouche, "start", start_picture_loop)
    monkeypatch.setattr(runner.gamenight_tracker, "start", lambda: events.append("gamenight-loop"))

    run(runner.on_ready())
    run(runner.on_ready())  # a reconnection must not start everything again

    assert events == ["pictures-loop", "gamenight-loop"]


def test_the_web_page_is_started_before_the_bot_connects(monkeypatch):
    started = []

    async def fake_start():
        started.append(True)

    monkeypatch.setattr(runner, "start_web_server", fake_start)
    run(runner.setup_hook())
    assert started == [True]
