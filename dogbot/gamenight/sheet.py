"""Read the next game night from the shared Google spreadsheet."""
import asyncio
from datetime import date
from io import BytesIO

import aiohttp
from openpyxl import load_workbook

DATE_FORMAT = "%d/%m/%Y"
NEXT_GAMENIGHT_CELL = "L1"
REQUEST_TIMEOUT_SECONDS = 30


def sheet_url(sheet_id: str) -> str:
    # The documented export endpoint of Google Sheets (the sheet must be shared with "anyone with the link").
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=xlsx"


async def fetch_next_gamenight(sheet_id: str) -> str | None:
    """The content of the "next game night" cell as text, or None when it is empty."""
    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
    async with aiohttp.ClientSession(timeout=timeout) as session, session.get(sheet_url(sheet_id)) as response:
        response.raise_for_status()
        content = await response.read()
    return await asyncio.to_thread(_read_cell, content)


def _read_cell(content: bytes) -> str | None:
    workbook = load_workbook(BytesIO(content), data_only=True)
    value = workbook.active[NEXT_GAMENIGHT_CELL].value

    # The cell may hold a real date instead of text
    if isinstance(value, date):
        return value.strftime(DATE_FORMAT)
    if value is None or not str(value).strip():
        return None
    return str(value).strip()
