import io
from datetime import date, datetime

import pytest
import requests
from openpyxl import Workbook

from dogbot.gamenight import sheet
from dogbot.gamenight.messages import gamenight_message

TODAY = date(2026, 3, 14)


class TestMessages:
    def test_no_game_night_planned(self):
        assert gamenight_message("Aucune pour l'instant", TODAY) == "Pas de soirée gaming à l'horizon 😢"

    def test_game_night_today_pings_everyone(self):
        assert gamenight_message("14/03/2026", TODAY).startswith("@everyone")

    def test_upcoming_game_night(self):
        assert gamenight_message("21/03/2026", TODAY) == "Prochaine soirée gaming le 21/03/2026"


def workbook_bytes(value) -> bytes:
    workbook = Workbook()
    workbook.active["L1"] = value
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def serve(monkeypatch):
    """Make `requests.get` return the given spreadsheet content."""
    calls = []

    def serve_content(content, status=200):
        def fake_get(url, timeout=None):
            calls.append((url, timeout))
            response = requests.Response()
            response.status_code = status
            response._content = content
            return response

        monkeypatch.setattr(sheet.requests, "get", fake_get)
        return calls

    return serve_content


def test_the_sheet_is_downloaded_from_drive_with_a_timeout(serve):
    calls = serve(workbook_bytes("Aucune pour l'instant"))
    sheet.fetch_next_gamenight("abc123")
    assert calls == [("https://drive.google.com/uc?export=download&id=abc123", 30)]


def test_a_text_cell_is_returned_as_is(serve):
    serve(workbook_bytes("Aucune pour l'instant"))
    assert sheet.fetch_next_gamenight("id") == "Aucune pour l'instant"


def test_a_date_cell_is_formatted_like_the_text_dates(serve):
    serve(workbook_bytes(datetime(2026, 3, 21)))
    assert sheet.fetch_next_gamenight("id") == "21/03/2026"


def test_an_empty_cell_gives_none(serve):
    serve(workbook_bytes(None))
    assert sheet.fetch_next_gamenight("id") is None


def test_an_http_error_is_raised(serve):
    serve(b"", status=404)
    with pytest.raises(requests.HTTPError):
        sheet.fetch_next_gamenight("id")


def test_an_invalid_workbook_is_raised(serve):
    serve(b"definitely not an xlsx file")
    with pytest.raises(Exception):
        sheet.fetch_next_gamenight("id")
