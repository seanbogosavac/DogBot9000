import dogbot.bot.bot_runner as runner
from tests.conftest import run


def test_on_ready_imports_pictures_then_starts_the_loops_once(monkeypatch):
    events = []
    state = {"running": False}

    def start_picture_loop():
        state["running"] = True
        events.append("pictures-loop")

    monkeypatch.setattr(runner, "import_all_images", lambda: events.append("import"))
    monkeypatch.setattr(runner.daily_pistouche, "is_running", lambda: state["running"])
    monkeypatch.setattr(runner.daily_pistouche, "start", start_picture_loop)
    monkeypatch.setattr(runner.gamenight_tracker, "start", lambda: events.append("gamenight-loop"))

    run(runner.on_ready())
    run(runner.on_ready())  # a reconnection must not start everything again

    assert events == ["import", "pictures-loop", "gamenight-loop"]
