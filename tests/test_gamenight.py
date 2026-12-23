import io
from datetime import date, datetime

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from openpyxl import Workbook

from dogbot.gamenight import sheet
from dogbot.gamenight.messages import gamenight_message
from tests.conftest import run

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
def fetch(monkeypatch):
    """`fetch(content, status)` runs the sheet download against a local server serving that content."""
    def fetch_from_server(content, status=200):
        requests = []

        async def serve(request):
            requests.append(request.rel_url)
            return web.Response(body=content, status=status)

        async def download():
            app = web.Application()
            app.router.add_get("/{tail:.*}", serve)
            async with TestServer(app) as server:
                monkeypatch.setattr(sheet, "sheet_url", lambda sheet_id: str(server.make_url(f"/sheet/{sheet_id}")))
                return await sheet.fetch_next_gamenight("abc123")

        return run(download()), requests

    return fetch_from_server


def test_the_sheet_is_downloaded_from_the_google_sheets_export_endpoint():
    assert sheet.sheet_url("abc123") == "https://docs.google.com/spreadsheets/d/abc123/export?format=xlsx"


def test_the_sheet_id_is_requested(fetch):
    _, requests = fetch(workbook_bytes("Aucune pour l'instant"))
    assert [str(url) for url in requests] == ["/sheet/abc123"]


def test_a_text_cell_is_returned_as_is(fetch):
    assert fetch(workbook_bytes("  Aucune pour l'instant "))[0] == "Aucune pour l'instant"


def test_a_date_cell_is_formatted_like_the_text_dates(fetch):
    assert fetch(workbook_bytes(datetime(2026, 3, 21)))[0] == "21/03/2026"


def test_an_empty_cell_gives_none(fetch):
    assert fetch(workbook_bytes(None))[0] is None


def test_an_http_error_is_raised(fetch):
    with pytest.raises(aiohttp.ClientResponseError):
        fetch(b"", status=404)


def test_an_invalid_workbook_is_raised(fetch):
    with pytest.raises(Exception, match=r"zip|xlsx|file"):
        fetch(b"definitely not an xlsx file")

