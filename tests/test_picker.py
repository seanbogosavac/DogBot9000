import pytest

from dogbot import settings
from dogbot.images import picker


@pytest.fixture
def stocked(folders):
    folders["secret"].mkdir(parents=True)
    (folders["pictures"] / "rex.jpg").write_bytes(b"")
    (folders["secret"] / "ghost.jpg").write_bytes(b"")
    return folders


def test_a_normal_roll_picks_from_the_main_folder_without_message(stocked):
    pick = picker.pick_daily_image(rolled=1)
    assert pick.path == stocked["pictures"] / "rex.jpg"
    assert pick.message == ""


def test_the_maximum_roll_picks_from_the_secret_folder(stocked):
    pick = picker.pick_daily_image(rolled=settings.ROLL_MAX)
    assert pick.path == stocked["secret"] / "ghost.jpg"
    assert pick.message == settings.SECRET_MESSAGE


def test_the_secret_folder_is_not_picked_from_a_normal_roll(stocked):
    # The "secret" subfolder lives inside the main folder but is not a picture
    picks = {picker.pick_daily_image(rolled=1).path.name for _ in range(20)}
    assert picks == {"rex.jpg"}


def test_the_roll_stays_within_bounds():
    rolls = {picker.roll() for _ in range(500)}
    assert min(rolls) >= 1 and max(rolls) <= settings.ROLL_MAX


def test_an_unspecified_roll_is_drawn_randomly(stocked, monkeypatch):
    monkeypatch.setattr(picker, "roll", lambda: settings.ROLL_MAX)
    assert picker.pick_daily_image().message == settings.SECRET_MESSAGE


def test_a_missing_folder_gives_nothing(folders):
    assert picker.pick_daily_image(rolled=1) is None


def test_an_empty_folder_gives_nothing(folders):
    folders["pictures"].mkdir()
    assert picker.pick_daily_image(rolled=1) is None
