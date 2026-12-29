"""The price chart: a line over a soft fill, with the high, low and latest day labelled."""

from math import ceil, floor

from openpyxl.chart import AreaChart, LineChart, Reference
from openpyxl.chart.axis import DateAxis
from openpyxl.chart.label import DataLabel, DataLabelList
from openpyxl.chart.marker import DataPoint, Marker
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.fill import GradientFillProperties, GradientStop, LinearShadeProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties

from .style import INK, MUTED, PRICE, RED, RULE

AXIS_STEP = 50
HIDDEN_LABEL_PARTS = {
    "showSerName": False,
    "showCatName": False,
    "showLegendKey": False,
    "showPercent": False,
}


def price_chart(sheet, history, title):
    """Chart the closing prices of a daily sheet: dates in column A, closes in column B."""
    closes = [row["close"] for row in history]
    chart, line = AreaChart(), LineChart()
    for part in (chart, line):
        _plot_closes(part, sheet, last_row=len(closes) + 1)
    _style_area(chart.series[0])
    _style_line(line.series[0], closes)
    chart += line

    chart.title = title
    chart.title.tx.rich.p[0].pPr = ParagraphProperties(defRPr=_font(1800, INK, bold=True))
    chart.title.overlay = False
    chart.legend = None
    chart.roundedCorners = False
    chart.height, chart.width = 14, 28
    chart.graphical_properties = GraphicalProperties(solidFill="FFFFFF", ln=_solid(RULE))
    _style_axes(chart, closes)
    return chart


def _plot_closes(part, sheet, last_row):
    prices = Reference(sheet, min_col=2, min_row=1, max_row=last_row)
    days = Reference(sheet, min_col=1, min_row=2, max_row=last_row)
    part.add_data(prices, titles_from_data=True)
    part.set_categories(days)
    # The sheet lists the newest day first; the date axis puts the oldest on the left.
    part.x_axis = DateAxis(crossAx=100, majorUnit=7, majorTimeUnit="days")
    part.y_axis.crossAx = 500


def _style_area(series):
    fade = GradientFillProperties(
        gsLst=[GradientStop(pos=0, srgbClr="F2A59D"), GradientStop(pos=100000, srgbClr="FFFFFF")],
        lin=LinearShadeProperties(ang=5400000),
    )
    series.graphicalProperties = GraphicalProperties(gradFill=fade, ln=LineProperties(noFill=True))


def _style_line(series, closes):
    series.smooth = False
    series.graphicalProperties = GraphicalProperties(
        ln=LineProperties(solidFill=RED, w=34000, cap="rnd")
    )
    # A dot on every day shows where to point: Excel then displays that day's date and price.
    series.marker = _dot(size=6, fill="FFFFFF", outline=LineProperties(solidFill=RED, w=15000))

    # Excel numbers the points along the date axis, so the oldest day is point 0.
    high, low = closes.index(max(closes)), closes.index(min(closes))
    labels = []
    for index in sorted({high, low, len(closes) - 1}):
        dot = _dot(size=11, fill=RED, outline=LineProperties(solidFill="FFFFFF", w=19000))
        series.dPt.append(DataPoint(idx=index, marker=dot, spPr=series.graphicalProperties))
        labels.append(_price_label(index, position="b" if index == low else "t"))
    series.dLbls = DataLabelList(dLbl=labels, showVal=False, **HIDDEN_LABEL_PARTS)


def _price_label(index, position):
    return DataLabel(
        idx=index,
        dLblPos=position,
        numFmt=PRICE,
        txPr=_rich_text(1300, INK, bold=True),
        showVal=True,
        **HIDDEN_LABEL_PARTS,
    )


def _style_axes(chart, closes):
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.txPr = _rich_text(1200, MUTED)
        axis.majorTickMark = "none"
    chart.x_axis.number_format = "dd.mm"
    chart.x_axis.graphicalProperties = GraphicalProperties(ln=_solid("BDB9B5"))
    chart.y_axis.number_format = "#,##0"
    chart.y_axis.graphicalProperties = GraphicalProperties(ln=LineProperties(noFill=True))
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=_solid("ECE9E6"))

    margin = (max(closes) - min(closes)) * 0.15 or 1
    chart.y_axis.scaling.min = floor((min(closes) - margin) / AXIS_STEP) * AXIS_STEP
    chart.y_axis.scaling.max = ceil((max(closes) + margin) / AXIS_STEP) * AXIS_STEP


def _dot(size, fill, outline):
    marker = Marker(symbol="circle", size=size)
    marker.graphicalProperties = GraphicalProperties(solidFill=fill, ln=outline)
    return marker


def _solid(color):
    return LineProperties(solidFill=color)


def _font(size, color, bold=False):
    """Character style; the size is in hundredths of a point."""
    return CharacterProperties(sz=size, b=bold, solidFill=color)


def _rich_text(size, color, bold=False):
    font = _font(size, color, bold)
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=font), endParaRPr=font)])
