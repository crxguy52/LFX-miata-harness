"""Step 1: read the signal list spreadsheet."""

import logging
from dataclasses import dataclass
from pathlib import Path

import openpyxl

log = logging.getLogger(__name__)


@dataclass
class SignalList:
    title: str               # e.g. "Table Rev 4"
    header: list[str]        # column headings
    rows: list[list[str]]    # one list of cell strings per signal


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    if any(c in text for c in "\r\n"):
        # Table rows are one line high; a line break (Alt+Enter in Excel) would overflow.
        log.warning("Line break in cell %r replaced with a space", text)
        text = " ".join(text.split())
    return text


def read_signal_list(xlsx_path: Path, sheet_cfg: dict) -> SignalList:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    ws = wb.worksheets[0]

    title = _cell_text(ws[sheet_cfg["title_cell"]].value)
    header_row = sheet_cfg["header_row"]
    header = [_cell_text(v) for v in next(ws.iter_rows(min_row=header_row, max_row=header_row,
                                                       values_only=True))]
    while header and not header[-1]:
        header.pop()  # trailing empty columns
    if not all(header):
        raise ValueError(f"Blank heading in row {header_row}: {header}")
    n_cols = len(header)

    rows = []
    for values in ws.iter_rows(min_row=sheet_cfg["first_data_row"], values_only=True):
        cells = [_cell_text(v) for v in values[:n_cols]]
        cells += [""] * (n_cols - len(cells))  # short rows
        if not any(cells):
            continue  # skip blank rows (the sheet ends with one)
        rows.append(cells)
    wb.close()

    log.info("Read %d signals from %s (%s, columns: %s)",
             len(rows), xlsx_path.name, title, " | ".join(header))
    return SignalList(title=title, header=header, rows=rows)
