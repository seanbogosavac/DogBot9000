"""Read the next game night from the shared Google Drive spreadsheet."""
from datetime import date
from io import BytesIO

import requests
from openpyxl import load_workbook

DATE_FORMAT = "%d/%m/%Y"
NEXT_GAMENIGHT_CELL = "L1"
REQUEST_TIMEOUT_SECONDS = 30


def sheet_url(sheet_id: str) -> str:
    return f"https://drive.google.com/uc?export=download&id={sheet_id}"


def fetch_next_gamenight(sheet_id: str) -> str | None:
    """The content of the "next game night" cell as text, or None when it is empty.

    Blocking (network + parsing): call it with `asyncio.to_thread`.
    """
    response = requests.get(sheet_url(sheet_id), timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    workbook = load_workbook(BytesIO(response.content), data_only=True)
    value = workbook.active[NEXT_GAMENIGHT_CELL].value

    # The cell may hold a real date instead of text
    if isinstance(value, date):
        return value.strftime(DATE_FORMAT)
    if value is None or not str(value).strip():
        return None
    return str(value).strip()
