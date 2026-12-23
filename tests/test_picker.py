import itertools

import pytest

from dogbot import settings, state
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


def test_a_posted_picture_is_not_picked_again_before_the_others(folders):
    folders["pictures"].mkdir()
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (folders["pictures"] / name).write_bytes(b"")

    names = []
    for _ in range(3):
        pick = picker.pick_daily_image(rolled=1)
        picker.mark_posted(pick)
        names.append(pick.path.name)

    assert sorted(names) == ["a.jpg", "b.jpg", "c.jpg"]


def test_the_next_cycle_never_starts_with_the_last_picture(folders):
    folders["pictures"].mkdir()
    for name in ("a.jpg", "b.jpg"):
        (folders["pictures"] / name).write_bytes(b"")

    names = []
    for _ in range(20):
        pick = picker.pick_daily_image(rolled=1)
        picker.mark_posted(pick)
        names.append(pick.path.name)

    assert all(a != b for a, b in itertools.pairwise(names))


def test_a_single_picture_is_posted_every_day(folders):
    folders["pictures"].mkdir()
    (folders["pictures"] / "a.jpg").write_bytes(b"")
    for _ in range(3):
        pick = picker.pick_daily_image(rolled=1)
        picker.mark_posted(pick)
        assert pick.path.name == "a.jpg"


def test_the_secret_and_normal_folders_have_their_own_cycle(stocked):
    picker.mark_posted(picker.pick_daily_image(rolled=1))
    pick = picker.pick_daily_image(rolled=settings.ROLL_MAX)
    assert pick.path.name == "ghost.jpg"
    assert not pick.start_over


def test_the_skipped_names_are_left_out(folders):
    folders["pictures"].mkdir()
    for name in ("a.jpg", "b.jpg"):
        (folders["pictures"] / name).write_bytes(b"")
    assert {picker.pick_daily_image(rolled=1, skip={"a.jpg"}).path.name for _ in range(10)} == {"b.jpg"}
    assert picker.pick_daily_image(rolled=1, skip={"a.jpg", "b.jpg"}) is None


def test_a_picture_that_is_only_chosen_is_not_remembered(stocked):
    picker.pick_daily_image(rolled=1)
    assert state.posted_pictures("normal") == []
