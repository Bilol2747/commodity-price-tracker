"""Builds the downloadable Excel workbook, one per interface language."""

from datetime import date, datetime, timedelta, timezone
from math import ceil, floor

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .store import is_stale

TASHKENT = timezone(timedelta(hours=5))
PRICE, PERCENT, DAY, MOMENT = "#,##0.00", "+0.00%;-0.00%;0.00%", "dd.mm.yyyy", "dd.mm.yyyy hh:mm"

TEXT = {
    "en": {
        "summary": "Summary", "log": "Fetch log", "aluminium": "Aluminium", "pvc": "PVC",
        "material": "Material", "symbol": "Symbol", "price": "Price", "currency": "Currency",
        "unit": "Unit", "t": "tonne", "change": "Change", "change_pct": "Change, %",
        "previous": "Previous close", "market_time": "Price time (Tashkent)",
        "fetched_at": "Fetched at (Tashkent)", "status": "Status", "source": "Source",
        "ok": "OK", "stale": "Source has not updated this price recently",
        "error": "Last fetch failed, showing the previous price",
        "date": "Date", "open": "Open", "high": "High", "low": "Low", "close": "Close",
    },
    "ru": {
        "summary": "Сводка", "log": "Журнал загрузок", "aluminium": "Алюминий", "pvc": "ПВХ",
        "material": "Материал", "symbol": "Символ", "price": "Цена", "currency": "Валюта",
        "unit": "Единица", "t": "тонна", "change": "Изменение", "change_pct": "Изменение, %",
        "previous": "Предыдущее закрытие", "market_time": "Время цены (Ташкент)",
        "fetched_at": "Загружено (Ташкент)", "status": "Статус", "source": "Источник",
        "ok": "OK", "stale": "Источник давно не обновлял эту цену",
        "error": "Последняя загрузка не удалась, показана прежняя цена",
        "date": "Дата", "open": "Открытие", "high": "Максимум", "low": "Минимум", "close": "Закрытие",
    },
    "uz": {
        "summary": "Umumiy", "log": "Yuklash jurnali", "aluminium": "Alyuminiy", "pvc": "PVX",
        "material": "Material", "symbol": "Belgi", "price": "Narx", "currency": "Valyuta",
        "unit": "Birlik", "t": "tonna", "change": "O‘zgarish", "change_pct": "O‘zgarish, %",
        "previous": "Oldingi yopilish", "market_time": "Narx vaqti (Toshkent)",
        "fetched_at": "Olingan vaqti (Toshkent)", "status": "Holat", "source": "Manba",
        "ok": "OK", "stale": "Manba bu narxni anchadan beri yangilamagan",
        "error": "Oxirgi yuklash muvaffaqiyatsiz, avvalgi narx ko‘rsatilgan",
        "date": "Sana", "open": "Ochilish", "high": "Eng yuqori", "low": "Eng past", "close": "Yopilish",
    },
}


def build(data, language, path):
    text = TEXT[language]
    book = Workbook()
    _summary(book.active, data, text)
    for key, material in data["materials"].items():
        _history(book.create_sheet(text[key]), material, text)
    _fetch_log(book.create_sheet(text["log"]), data, text)
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _summary(sheet, data, text):
    sheet.title = text["summary"]
    now = datetime.now(timezone.utc)
    rows = []
    for key, m in data["materials"].items():
        status = "error" if m.get("error") else "stale" if is_stale(m, now) else "ok"
        percent = m.get("change_pct")
        rows.append([
            text[key], m["symbol"], m.get("last"), m.get("currency"), text[m["unit"]],
            m.get("change"), None if percent is None else percent / 100, m.get("previous_close"),
            _local(m.get("market_time")), _local(m.get("fetched_at")), text[status], m["source_url"],
        ])
    names = ("material", "symbol", "price", "currency", "unit", "change", "change_pct",
             "previous", "market_time", "fetched_at", "status", "source")
    formats = {3: PRICE, 6: PRICE, 7: PERCENT, 8: PRICE, 9: MOMENT, 10: MOMENT}
    _table(sheet, [text[n] for n in names], rows, formats)
    for row in range(2, sheet.max_row + 1):
        cell = sheet.cell(row, 12)
        cell.hyperlink, cell.style = cell.value, "Hyperlink"


def _history(sheet, material, text):
    rows = [
        [date.fromisoformat(r["date"]), r["open"], r["high"], r["low"], r["close"], material.get("currency")]
        for r in material["history"]
    ]
    names = ("date", "open", "high", "low", "close", "currency")
    _table(sheet, [text[n] for n in names], rows, {1: DAY, 2: PRICE, 3: PRICE, 4: PRICE, 5: PRICE})
    if len(rows) < 2:
        return
    chart = LineChart()
    chart.title = f"{sheet.title}, {material.get('currency')} / {text[material['unit']]}"
    chart.add_data(Reference(sheet, min_col=5, min_row=1, max_row=len(rows) + 1), titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=len(rows) + 1))
    chart.legend = None
    chart.height, chart.width = 9, 20
    chart.x_axis.number_format = "dd.mm"
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.y_axis.number_format = "#,##0"
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E1E5EA"))
    line = chart.series[0]
    line.smooth = False
    line.graphicalProperties.line.solidFill = "257DE0"
    line.graphicalProperties.line.width = 22000
    closes = [r["close"] for r in material["history"]]
    margin = (max(closes) - min(closes)) * 0.1 or 1
    chart.y_axis.scaling.min = floor((min(closes) - margin) / 50) * 50
    chart.y_axis.scaling.max = ceil((max(closes) + margin) / 50) * 50
    sheet.add_chart(chart, "H2")


def _fetch_log(sheet, data, text):
    rows = [
        [_local(r["fetched_at"]), text[r["material"]], r["price"], r["currency"],
         _local(r["market_time"]), "OK" if r["status"] == "ok" else text["error"]]
        for r in reversed(data["fetch_log"])
    ]
    names = ("fetched_at", "material", "price", "currency", "market_time", "status")
    _table(sheet, [text[n] for n in names], rows, {1: MOMENT, 3: PRICE, 5: MOMENT})


def _table(sheet, header, rows, formats):
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2A37")
        cell.alignment = Alignment(vertical="center")
    for column, number_format in formats.items():
        sheet.cell(1, column).alignment = Alignment(horizontal="right", vertical="center")
        for row in range(2, sheet.max_row + 1):
            sheet.cell(row, column).number_format = number_format
    for index, name in enumerate(header, 1):
        longest = max([len(name)] + [
            16 if isinstance(r[index - 1], datetime) else 12 if isinstance(r[index - 1], (date, float))
            else len(str(r[index - 1] or "")) for r in rows
        ])
        sheet.column_dimensions[get_column_letter(index)].width = longest + 4
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def _local(value):
    """Excel has no time zones, so times are written as Tashkent local time."""
    return datetime.fromisoformat(value).astimezone(TASHKENT).replace(tzinfo=None) if value else None
