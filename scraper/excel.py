"""Builds the downloadable Excel workbook, one per interface language."""

from datetime import date, datetime, timedelta, timezone
from math import ceil, floor

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.axis import DateAxis
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .store import is_stale

TASHKENT = timezone(timedelta(hours=5))
PRICE, DAY, MOMENT = "#,##0.00", "dd.mm.yyyy", "dd.mm.yyyy hh:mm"
CHANGE = "[Color10]+#,##0.00;[Red]-#,##0.00;0.00"
PERCENT = "[Color10]+0.00%;[Red]-0.00%;0.00%"
INK, RED, RULE = "262626", "D62A1B", "D9D6D3"
LINE = Border(bottom=Side(style="thin", color=RULE))

TEXT = {
    "en": {
        "title": "Raw material prices", "subtitle": "Source: investing.com. Times are in Tashkent time.",
        "summary": "Summary", "log": "Fetch log", "aluminium": "Aluminium", "pvc": "PVC", "t": "tonne",
        "indicator": "Indicator", "price": "Price", "unit": "Unit", "change": "Change vs previous day",
        "change_pct": "Change vs previous day, %", "d7": "Change over 7 days, %", "d30": "Change over 30 days, %",
        "previous": "Previous close", "market_time": "Price time", "fetched_at": "Fetched at",
        "status": "Status", "source": "Source page", "material": "Material", "currency": "Currency",
        "ok": "Up to date", "stale": "Source has not updated this price recently",
        "error": "Last fetch failed, previous price shown", "fetched": "Fetched", "failed": "Failed",
        "date": "Date", "open": "Open", "high": "High", "low": "Low", "close": "Close", "day_pct": "Change, %",
    },
    "ru": {
        "title": "Цены на сырьё", "subtitle": "Источник: investing.com. Время ташкентское.",
        "summary": "Сводка", "log": "Журнал загрузок", "aluminium": "Алюминий", "pvc": "ПВХ", "t": "тонна",
        "indicator": "Показатель", "price": "Цена", "unit": "Единица", "change": "Изменение к предыдущему дню",
        "change_pct": "Изменение к предыдущему дню, %", "d7": "Изменение за 7 дней, %",
        "d30": "Изменение за 30 дней, %", "previous": "Предыдущее закрытие", "market_time": "Время цены",
        "fetched_at": "Получено", "status": "Статус", "source": "Страница источника", "material": "Материал",
        "currency": "Валюта", "ok": "Актуально", "stale": "Источник давно не обновлял эту цену",
        "error": "Последняя загрузка не удалась, показана прежняя цена", "fetched": "Получено", "failed": "Ошибка",
        "date": "Дата", "open": "Открытие", "high": "Максимум", "low": "Минимум", "close": "Закрытие",
        "day_pct": "Изменение, %",
    },
    "uz": {
        "title": "Xomashyo narxlari", "subtitle": "Manba: investing.com. Vaqt Toshkent bo‘yicha.",
        "summary": "Umumiy", "log": "Yuklash jurnali", "aluminium": "Alyuminiy", "pvc": "PVX", "t": "tonna",
        "indicator": "Ko‘rsatkich", "price": "Narx", "unit": "Birlik", "change": "Oldingi kunga nisbatan",
        "change_pct": "Oldingi kunga nisbatan, %", "d7": "7 kunlik o‘zgarish, %", "d30": "30 kunlik o‘zgarish, %",
        "previous": "Oldingi yopilish", "market_time": "Narx vaqti", "fetched_at": "Olingan vaqti",
        "status": "Holati", "source": "Manba sahifasi", "material": "Material", "currency": "Valyuta",
        "ok": "Yangi", "stale": "Manba bu narxni anchadan beri yangilamagan",
        "error": "Oxirgi yuklash muvaffaqiyatsiz, avvalgi narx ko‘rsatilgan", "fetched": "Olindi", "failed": "Xato",
        "date": "Sana", "open": "Ochilish", "high": "Eng yuqori", "low": "Eng past", "close": "Yopilish",
        "day_pct": "O‘zgarish, %",
    },
}


def build(data, language, path):
    text = TEXT[language]
    book = Workbook()
    _summary(book.active, data, text)
    chart_row = 4
    for key, material in data["materials"].items():
        sheet = book.create_sheet(text[key])
        _history(sheet, material, text)
        if len(material["history"]) > 1:
            book.worksheets[0].add_chart(_chart(sheet, material, text), f"E{chart_row}")
            chart_row += 21
    _fetch_log(book.create_sheet(text["log"]), data, text)
    for sheet in book:
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def _summary(sheet, data, text):
    """One column per material, so the two can be read side by side."""
    sheet.title = text["summary"]
    sheet["A1"], sheet["A2"] = text["title"], text["subtitle"]
    sheet["A1"].font = Font(bold=True, size=16, color=RED)
    sheet["A2"].font = Font(color="666462")
    sheet.row_dimensions[1].height = 28
    sheet["A1"].alignment = Alignment(vertical="center")

    materials = data["materials"]
    sheet.append([])
    sheet.append([text["indicator"], *(text[key] for key in materials)])
    _header(sheet, 4, right_from=2)

    now = datetime.now(timezone.utc)
    lines = [
        ("price", PRICE, lambda m: m.get("last")),
        ("unit", None, lambda m: f"{m['currency']} / {text[m['unit']]}" if m.get("currency") else None),
        ("change", CHANGE, lambda m: m.get("change")),
        ("change_pct", PERCENT, lambda m: None if m.get("change_pct") is None else m["change_pct"] / 100),
        ("d7", PERCENT, lambda m: _change_over(m, 7)),
        ("d30", PERCENT, lambda m: _change_over(m, 30)),
        ("open", PRICE, lambda m: m.get("open")),
        ("high", PRICE, lambda m: m.get("high")),
        ("low", PRICE, lambda m: m.get("low")),
        ("previous", PRICE, lambda m: m.get("previous_close")),
        ("market_time", MOMENT, lambda m: _local(m.get("market_time"))),
        ("fetched_at", MOMENT, lambda m: _local(m.get("fetched_at"))),
        ("status", None, lambda m: text["error" if m.get("error") else "stale" if is_stale(m, now) else "ok"]),
        ("source", None, lambda m: m["source_url"]),
    ]
    for name, number_format, value in lines:
        values = [value(m) for m in materials.values()]
        sheet.append([text[name], *("–" if v is None else v for v in values)])
        row = sheet.max_row
        for cell in sheet[row]:
            cell.border = LINE
            cell.alignment = Alignment(horizontal="left" if cell.column == 1 else "right", vertical="center", wrap_text=True)
            if number_format and cell.column > 1:
                cell.number_format = number_format
            if name == "price":
                cell.font = Font(bold=True, size=14)
            if name == "source" and cell.column > 1:
                cell.hyperlink, cell.value = cell.value, "investing.com"
                cell.font = Font(underline="single", color="0563C1")
        sheet.row_dimensions[row].height = {"price": 26, "status": 42}.get(name, 20)
    sheet.column_dimensions["A"].width = 34
    for column in range(2, len(materials) + 2):
        sheet.column_dimensions[get_column_letter(column)].width = 32
    sheet.freeze_panes = "A5"


def _history(sheet, material, text):
    rows, before = [], None
    for r in material["history"]:
        rows.append([date.fromisoformat(r["date"]), r["close"], r["close"] / before - 1 if before else None,
                     r["open"], r["high"], r["low"], material.get("currency")])
        before = r["close"]
    names = ("date", "close", "day_pct", "open", "high", "low", "currency")
    _table(sheet, [text[n] for n in names], rows[::-1], {1: DAY, 2: PRICE, 3: PERCENT, 4: PRICE, 5: PRICE, 6: PRICE})
    if len(rows) > 1:
        sheet.add_chart(_chart(sheet, material, text), "I2")


def _chart(sheet, material, text):
    """Closing prices from a daily sheet. The date axis puts the oldest day on the left."""
    last_row = len(material["history"]) + 1
    chart = LineChart()
    chart.title = f"{sheet.title}, {material.get('currency')} / {text[material['unit']]}"
    chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=last_row), titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=last_row))
    chart.legend = None
    chart.height, chart.width = 10, 22
    chart.x_axis = DateAxis(crossAx=100, majorUnit=7, majorTimeUnit="days")
    chart.x_axis.number_format = "dd.mm"
    chart.y_axis.crossAx = 500
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.y_axis.number_format = "#,##0"
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E1E5EA"))
    line = chart.series[0]
    line.smooth = False
    line.graphicalProperties.line.solidFill = RED
    line.graphicalProperties.line.width = 22000
    closes = [r["close"] for r in material["history"]]
    margin = (max(closes) - min(closes)) * 0.1 or 1
    chart.y_axis.scaling.min = floor((min(closes) - margin) / 50) * 50
    chart.y_axis.scaling.max = ceil((max(closes) + margin) / 50) * 50
    return chart


def _fetch_log(sheet, data, text):
    rows = [
        [_local(r["fetched_at"]), text[r["material"]], r["price"], r["currency"],
         _local(r["market_time"]), text["fetched" if r["status"] == "ok" else "failed"]]
        for r in reversed(data["fetch_log"])
    ]
    names = ("fetched_at", "material", "price", "currency", "market_time", "status")
    _table(sheet, [text[n] for n in names], rows, {1: MOMENT, 3: PRICE, 5: MOMENT})


def _table(sheet, header, rows, formats):
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    _header(sheet, 1)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.border = LINE
            cell.alignment = Alignment(horizontal="center")
            if cell.column in formats:
                cell.number_format = formats[cell.column]
    for index, name in enumerate(header, 1):
        sheet.column_dimensions[get_column_letter(index)].width = max(len(name) + 5, 19 if formats.get(index) == MOMENT else 14)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def _header(sheet, row, right_from=None):
    sheet.row_dimensions[row].height = 24
    for cell in sheet[row]:
        side = "center" if right_from is None else "right" if cell.column >= right_from else "left"
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=INK)
        cell.alignment = Alignment(horizontal=side, vertical="center")


def _change_over(material, days):
    """Same rule as the web page: from the last close at least `days` days before the newest one."""
    history = material["history"]
    if not history:
        return None
    limit = date.fromisoformat(history[-1]["date"]) - timedelta(days=days)
    earlier = [r for r in history if date.fromisoformat(r["date"]) <= limit]
    return history[-1]["close"] / earlier[-1]["close"] - 1 if earlier else None


def _local(value):
    """Excel has no time zones, so times are written as Tashkent local time."""
    return datetime.fromisoformat(value).astimezone(TASHKENT).replace(tzinfo=None) if value else None
