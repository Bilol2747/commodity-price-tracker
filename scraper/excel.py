"""Builds the downloadable Excel workbook, one per interface language."""

from datetime import date, datetime, timedelta, timezone
from math import ceil, floor

from openpyxl import Workbook
from openpyxl.chart import AreaChart, LineChart, Reference
from openpyxl.chart.axis import DateAxis
from openpyxl.chart.label import DataLabel, DataLabelList
from openpyxl.chart.marker import DataPoint, Marker
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.fill import GradientFillProperties, GradientStop, LinearShadeProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .store import is_stale

TASHKENT = timezone(timedelta(hours=5))
PRICE, DAY, MOMENT = "#,##0.00", "dd.mm.yyyy", "dd.mm.yyyy hh:mm"
CHANGE = "[Color10]+#,##0.00;[Red]-#,##0.00;0.00"
PERCENT = "[Color10]+0.00%;[Red]-0.00%;0.00%"
INK, RED, RULE, MUTED = "262626", "D62A1B", "D9D6D3", "666462"
SIZE = 14  # body text, in points
LINE = Border(bottom=Side(style="thin", color=RULE))

TEXT = {
    "en": {
        "title": "Raw material prices", "subtitle": "Source: investing.com. Times are in Tashkent time.",
        "summary": "Summary", "aluminium": "Aluminium", "pvc": "PVC", "t": "tonne",
        "indicator": "Indicator", "price": "Price", "unit": "Unit", "change": "Change vs previous day",
        "change_pct": "Change vs previous day, %", "d7": "Change over 7 days, %", "d30": "Change over 30 days, %",
        "previous": "Previous close", "market_time": "Price time", "fetched_at": "Fetched at",
        "status": "Status", "source": "Source page", "currency": "Currency",
        "ok": "Up to date", "stale": "Source has not updated this price recently",
        "error": "Last fetch failed, previous price shown",
        "date": "Date", "open": "Open", "high": "High", "low": "Low", "close": "Close", "day_pct": "Change, %",
    },
    "ru": {
        "title": "Цены на сырьё", "subtitle": "Источник: investing.com. Время ташкентское.",
        "summary": "Сводка", "aluminium": "Алюминий", "pvc": "ПВХ", "t": "тонна",
        "indicator": "Показатель", "price": "Цена", "unit": "Единица", "change": "Изменение к предыдущему дню",
        "change_pct": "Изменение к предыдущему дню, %", "d7": "Изменение за 7 дней, %",
        "d30": "Изменение за 30 дней, %", "previous": "Предыдущее закрытие", "market_time": "Время цены",
        "fetched_at": "Получено", "status": "Статус", "source": "Страница источника",
        "currency": "Валюта", "ok": "Актуально", "stale": "Источник давно не обновлял эту цену",
        "error": "Последняя загрузка не удалась, показана прежняя цена",
        "date": "Дата", "open": "Открытие", "high": "Максимум", "low": "Минимум", "close": "Закрытие",
        "day_pct": "Изменение, %",
    },
    "uz": {
        "title": "Xomashyo narxlari", "subtitle": "Manba: investing.com. Vaqt Toshkent bo‘yicha.",
        "summary": "Umumiy", "aluminium": "Alyuminiy", "pvc": "PVX", "t": "tonna",
        "indicator": "Ko‘rsatkich", "price": "Narx", "unit": "Birlik", "change": "Oldingi kunga nisbatan",
        "change_pct": "Oldingi kunga nisbatan, %", "d7": "7 kunlik o‘zgarish, %", "d30": "30 kunlik o‘zgarish, %",
        "previous": "Oldingi yopilish", "market_time": "Narx vaqti", "fetched_at": "Olingan vaqti",
        "status": "Holati", "source": "Manba sahifasi", "currency": "Valyuta",
        "ok": "Yangi", "stale": "Manba bu narxni anchadan beri yangilamagan",
        "error": "Oxirgi yuklash muvaffaqiyatsiz, avvalgi narx ko‘rsatilgan",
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
    sheet["A1"].font = Font(bold=True, size=24, color=RED)
    sheet["A2"].font = Font(size=SIZE, color=MUTED)
    sheet.row_dimensions[1].height = 38
    sheet.row_dimensions[2].height = 22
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
            cell.font = Font(size=SIZE)
            cell.alignment = Alignment(horizontal="left" if cell.column == 1 else "right", vertical="center", wrap_text=True)
            if number_format and cell.column > 1:
                cell.number_format = number_format
            if name == "price":
                cell.font = Font(bold=True, size=20)
            if name == "source" and cell.column > 1:
                cell.hyperlink, cell.value = cell.value, "investing.com"
                cell.font = Font(size=SIZE, underline="single", color="0563C1")
        sheet.row_dimensions[row].height = {"price": 36, "status": 46}.get(name, 27)
    sheet.column_dimensions["A"].width = 46
    for column in range(2, len(materials) + 2):
        sheet.column_dimensions[get_column_letter(column)].width = 36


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
    """Closing prices from a daily sheet: a line over a soft fill, with the high, low and latest day labelled."""
    closes = [r["close"] for r in material["history"]]  # oldest first: Excel numbers points along the date axis
    last_row = len(closes) + 1
    prices = Reference(sheet, min_col=2, min_row=1, max_row=last_row)
    days = Reference(sheet, min_col=1, min_row=2, max_row=last_row)

    chart, line_chart = AreaChart(), LineChart()
    for part in (chart, line_chart):
        part.add_data(prices, titles_from_data=True)
        part.set_categories(days)
        # The date axis puts the oldest day on the left.
        part.x_axis = DateAxis(crossAx=100, majorUnit=7, majorTimeUnit="days")
        part.y_axis.crossAx = 500

    fade = GradientFillProperties(
        gsLst=[GradientStop(pos=0, srgbClr="F2A59D"), GradientStop(pos=100000, srgbClr="FFFFFF")],
        lin=LinearShadeProperties(ang=5400000),
    )
    chart.series[0].graphicalProperties = GraphicalProperties(gradFill=fade, ln=LineProperties(noFill=True))

    line = line_chart.series[0]
    line.smooth = False
    # A dot on every day shows where to point: Excel then displays that day's date and price.
    line.marker = Marker(symbol="circle", size=6)
    line.marker.graphicalProperties = GraphicalProperties(solidFill="FFFFFF", ln=LineProperties(solidFill=RED, w=15000))
    line.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill=RED, w=34000, cap="rnd"))
    high, low = closes.index(max(closes)), closes.index(min(closes))
    labels = []
    for index in sorted({high, low, len(closes) - 1}):
        dot = Marker(symbol="circle", size=11)
        dot.graphicalProperties = GraphicalProperties(solidFill=RED, ln=LineProperties(solidFill="FFFFFF", w=19000))
        line.dPt.append(DataPoint(idx=index, marker=dot, spPr=line.graphicalProperties))
        labels.append(DataLabel(idx=index, dLblPos="b" if index == low else "t", numFmt=PRICE, txPr=_chart_text(1300, INK, True),
                                showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False))
    line.dLbls = DataLabelList(dLbl=labels, showVal=False, showSerName=False, showCatName=False,
                               showLegendKey=False, showPercent=False)
    chart += line_chart

    chart.title = f"{sheet.title}, {material.get('currency')} / {text[material['unit']]}"
    chart.title.tx.rich.p[0].pPr = ParagraphProperties(defRPr=CharacterProperties(sz=1800, b=True, solidFill=INK))
    chart.title.overlay = False
    chart.legend = None
    chart.roundedCorners = False
    chart.height, chart.width = 14, 28
    chart.graphical_properties = GraphicalProperties(solidFill="FFFFFF", ln=LineProperties(solidFill=RULE))
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.txPr = _chart_text(1200, MUTED)
        axis.majorTickMark = "none"
    chart.x_axis.number_format = "dd.mm"
    chart.x_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill="BDB9B5"))
    chart.y_axis.number_format = "#,##0"
    chart.y_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="ECE9E6"))
    margin = (max(closes) - min(closes)) * 0.15 or 1
    chart.y_axis.scaling.min = floor((min(closes) - margin) / 50) * 50
    chart.y_axis.scaling.max = ceil((max(closes) + margin) / 50) * 50
    return chart


def _chart_text(size, color, bold=False):
    style = CharacterProperties(sz=size, b=bold, solidFill=color)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=style), endParaRPr=style)])


def _table(sheet, header, rows, formats):
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    _header(sheet, 1)
    for row in sheet.iter_rows(min_row=2):
        sheet.row_dimensions[row[0].row].height = 24
        for cell in row:
            cell.border = LINE
            cell.font = Font(size=SIZE, bold=cell.column == 2)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if cell.column in formats:
                cell.number_format = formats[cell.column]
    for index, name in enumerate(header, 1):
        sheet.column_dimensions[get_column_letter(index)].width = max(len(name) * 1.4 + 4, 18)


def _header(sheet, row, right_from=None):
    sheet.row_dimensions[row].height = 32
    for cell in sheet[row]:
        side = "center" if right_from is None else "right" if cell.column >= right_from else "left"
        cell.font = Font(bold=True, size=SIZE, color="FFFFFF")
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
