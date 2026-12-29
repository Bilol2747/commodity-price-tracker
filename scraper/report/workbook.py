"""Builds the workbook: a summary sheet, then one sheet of daily prices per material."""

from datetime import UTC, date, datetime, timedelta, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..store import is_stale
from .chart import price_chart
from .style import (
    CHANGE,
    DAY,
    INK,
    LINK,
    MOMENT,
    MUTED,
    PERCENT,
    PRICE,
    PRICE_SIZE,
    RED,
    RULE,
    TEXT_SIZE,
    TITLE_SIZE,
)
from .translations import TEXT

TASHKENT = timezone(timedelta(hours=5))
UNDERLINE = Border(bottom=Side(style="thin", color=RULE))

HEADER_ROW = 4  # on the summary sheet
CHART_ROWS = 21  # rows of the summary sheet that one chart takes up


def build(data, language, path):
    """Write the workbook in one language to `path`."""
    text = TEXT[language]
    book = Workbook()
    summary = book.active
    _fill_summary(summary, data["materials"], text)

    chart_row = HEADER_ROW
    for key, material in data["materials"].items():
        sheet = book.create_sheet(text[key])
        _fill_daily(sheet, material, text)
        if len(material["history"]) > 1:
            title = f"{text[key]}, {_unit(material, text)}"
            # A chart object belongs to one sheet, so each sheet gets its own.
            summary.add_chart(price_chart(sheet, material["history"], title), f"E{chart_row}")
            sheet.add_chart(price_chart(sheet, material["history"], title), "I2")
            chart_row += CHART_ROWS

    for sheet in book:
        _set_up_page(sheet)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _fill_summary(sheet, materials, text):
    """One column per material, so they can be read side by side."""
    sheet.title = text["summary"]
    sheet["A1"], sheet["A2"] = text["title"], text["subtitle"]
    sheet["A1"].font = Font(bold=True, size=TITLE_SIZE, color=RED)
    sheet["A1"].alignment = Alignment(vertical="center")
    sheet["A2"].font = Font(size=TEXT_SIZE, color=MUTED)
    sheet.row_dimensions[1].height = 38
    sheet.row_dimensions[2].height = 22

    sheet.append([])
    sheet.append([text["indicator"], *(text[key] for key in materials)])
    _style_header(sheet, HEADER_ROW, right_from=2)

    columns = [_indicators(material, text) for material in materials.values()]
    for name, (_, number_format) in columns[0].items():
        values = [column[name][0] for column in columns]
        sheet.append([text[name], *("–" if value is None else value for value in values)])
        _style_summary_row(sheet, name, number_format)

    sheet.column_dimensions["A"].width = 46
    for column in range(2, len(materials) + 2):
        sheet.column_dimensions[get_column_letter(column)].width = 36


def _indicators(material, text):
    """Summary rows of one material: name -> (value, number format)."""
    change_pct = material.get("change_pct")
    return {
        "price": (material.get("last"), PRICE),
        "unit": (_unit(material, text), None),
        "change": (material.get("change"), CHANGE),
        "change_pct": (None if change_pct is None else change_pct / 100, PERCENT),
        "d7": (_change_over(material["history"], 7), PERCENT),
        "d30": (_change_over(material["history"], 30), PERCENT),
        "open": (material.get("open"), PRICE),
        "high": (material.get("high"), PRICE),
        "low": (material.get("low"), PRICE),
        "previous": (material.get("previous_close"), PRICE),
        "market_time": (_local_time(material.get("market_time")), MOMENT),
        "fetched_at": (_local_time(material.get("fetched_at")), MOMENT),
        "status": (text[_status(material)], None),
        "source": (material["source_url"], None),
    }


def _style_summary_row(sheet, name, number_format):
    row = sheet.max_row
    sheet.row_dimensions[row].height = {"price": 36, "status": 46}.get(name, 27)
    label, *values = sheet[row]
    for cell in (label, *values):
        cell.border = UNDERLINE
        cell.font = Font(bold=True, size=PRICE_SIZE) if name == "price" else Font(size=TEXT_SIZE)
        cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
    label.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    for cell in values:
        if number_format:
            cell.number_format = number_format
        if name == "source":
            cell.hyperlink, cell.value = cell.value, "investing.com"
            cell.font = Font(size=TEXT_SIZE, underline="single", color=LINK)


def _fill_daily(sheet, material, text):
    """The daily prices of one material, newest first."""
    columns = {
        "date": DAY,
        "close": PRICE,
        "day_pct": PERCENT,
        "open": PRICE,
        "high": PRICE,
        "low": PRICE,
        "currency": None,
    }
    sheet.append([text[name] for name in columns])
    _style_header(sheet, 1)
    for row in reversed(_daily_rows(material)):
        sheet.append(row)

    for cells in sheet.iter_rows(min_row=2):
        sheet.row_dimensions[cells[0].row].height = 24
        for cell, number_format in zip(cells, columns.values(), strict=True):
            cell.border = UNDERLINE
            cell.font = Font(size=TEXT_SIZE, bold=cell.column_letter == "B")
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if number_format:
                cell.number_format = number_format
    for index, name in enumerate(columns, 1):
        width = max(len(text[name]) * 1.4 + 4, 18)
        sheet.column_dimensions[get_column_letter(index)].width = width


def _daily_rows(material):
    rows, previous = [], None
    for day in material["history"]:
        rows.append(
            [
                date.fromisoformat(day["date"]),
                day["close"],
                day["close"] / previous - 1 if previous else None,
                day["open"],
                day["high"],
                day["low"],
                material.get("currency"),
            ]
        )
        previous = day["close"]
    return rows


def _style_header(sheet, row, right_from=None):
    """White on black. Centred, or right-aligned from the given column on."""
    sheet.row_dimensions[row].height = 32
    for cell in sheet[row]:
        side = "center"
        if right_from is not None:
            side = "right" if cell.column >= right_from else "left"
        cell.font = Font(bold=True, size=TEXT_SIZE, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=INK)
        cell.alignment = Alignment(horizontal=side, vertical="center")


def _set_up_page(sheet):
    sheet.sheet_view.showGridLines = False
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True


def _unit(material, text):
    """For example "USD / tonne"; None before the first successful fetch."""
    if not material.get("currency"):
        return None
    return f"{material['currency']} / {text[material['unit']]}"


def _status(material):
    if material.get("error"):
        return "error"
    return "stale" if is_stale(material, datetime.now(UTC)) else "ok"


def _change_over(history, days):
    """Same rule as the web page: from the last close at least `days` days before the newest one."""
    if not history:
        return None
    limit = date.fromisoformat(history[-1]["date"]) - timedelta(days=days)
    earlier = [row for row in history if date.fromisoformat(row["date"]) <= limit]
    return history[-1]["close"] / earlier[-1]["close"] - 1 if earlier else None


def _local_time(value):
    """Excel has no time zones, so times are written as Tashkent local time."""
    if not value:
        return None
    return datetime.fromisoformat(value).astimezone(TASHKENT).replace(tzinfo=None)
