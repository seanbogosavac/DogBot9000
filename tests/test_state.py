import json
from datetime import date

from dogbot import settings, state


def state_file():
    return settings.PICTURES_DIR / settings.STATE_FILENAME


def test_an_empty_state_gives_no_memory():
    assert state.load() == {}
    assert state.last_post_date("picture") is None
    assert state.posted_pictures("normal") == []


def test_posts_are_remembered_per_job():
    state.record_post("picture", date(2026, 3, 21))
    state.record_post("gamenight", date(2026, 3, 20))
    assert state.last_post_date("picture") == date(2026, 3, 21)
    assert state.last_post_date("gamenight") == date(2026, 3, 20)


def test_the_state_is_stored_as_json_in_the_pictures_folder_and_survives_a_reload():
    state.record_picture("normal", "rex.jpg", start_over=False)
    assert json.loads(state_file().read_text()) == {"posted": {"normal": ["rex.jpg"]}}
    assert state.posted_pictures("normal") == ["rex.jpg"]


def test_starting_over_forgets_the_previous_pictures_only_of_that_folder():
    state.record_picture("normal", "a.jpg", start_over=False)
    state.record_picture("secret", "x.jpg", start_over=False)
    state.record_picture("normal", "b.jpg", start_over=True)
    assert state.posted_pictures("normal") == ["b.jpg"]
    assert state.posted_pictures("secret") == ["x.jpg"]


def test_a_corrupted_file_is_the_same_as_an_empty_one():
    settings.PICTURES_DIR.mkdir(parents=True)
    state_file().write_text("{not json")
    assert state.load() == {}
    state.record_post("picture", date(2026, 3, 21))  # and it is repaired by the next save
    assert state.last_post_date("picture") == date(2026, 3, 21)


def test_unexpected_content_is_ignored():
    settings.PICTURES_DIR.mkdir(parents=True)
    state_file().write_text(json.dumps({"last_post": {"picture": "yesterday"}, "posted": {"normal": "rex.jpg"}}))
    assert state.last_post_date("picture") is None
    assert state.posted_pictures("normal") == []


def test_a_write_failure_is_logged_and_not_raised(monkeypatch):
    settings.PICTURES_DIR.mkdir(parents=True)
    monkeypatch.setattr(state.os, "replace", lambda *args: (_ for _ in ()).throw(OSError("read-only")))
    state.record_post("picture", date(2026, 3, 21))  # must not raise
    assert not list(settings.PICTURES_DIR.iterdir())
