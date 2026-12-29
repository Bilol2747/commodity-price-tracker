import pytest
from openpyxl import load_workbook

from scraper import report, store
from scraper.investing import parse

from .samples import INFO, NOW, empty, page


@pytest.mark.parametrize("language", report.TEXT)
def test_workbook_has_real_numbers(tmp_path, language):
    data = empty()
    store.record_success(data, "aluminium", INFO, parse(page()), NOW)
    store.record_failure(data, "pvc", INFO, "never fetched", NOW)
    report.build(data, language, tmp_path / "prices.xlsx")
    book = load_workbook(tmp_path / "prices.xlsx")
    assert len(book.sheetnames) == 3
    assert book.worksheets[0]["B5"].value == 2602.9


def test_translations_are_complete():
    keys = [set(text) for text in report.TEXT.values()]
    assert keys[0] == keys[1] == keys[2]
