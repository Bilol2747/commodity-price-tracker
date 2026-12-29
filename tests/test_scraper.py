import json
from datetime import datetime, timedelta, timezone

import pytest
from openpyxl import load_workbook

from scraper import excel, store
from scraper.investing import ScrapeError, parse

NOW = datetime(2026, 12, 29, 6, 0, tzinfo=timezone.utc)
INFO = {"symbol": "MAL3", "unit": "t", "source_url": "https://example.com"}


def page(**price):
    quote = {"last": 2602.9, "change": -38, "changePcr": -1.44, "open": 2624.45, "high": 2651.5,
             "low": 2600, "currency": "USD", "lastUpdateTime": "1798136810000", **price}
    candles = [{"time": 1793232000000, "open": 3066.8, "high": 3089, "low": 3047, "close": 3071.25}]
    state = {"commodityStore": {"instrument": {"price": quote}}, "historicalDataStore": {"candles": candles}}
    return json.dumps({"props": {"pageProps": {"state": state}}})


def empty():
    return {"last_run": None, "materials": {}, "fetch_log": []}


def test_parse_reads_quote_and_history():
    quote = parse(page())
    assert (quote["last"], quote["currency"], quote["previous_close"]) == (2602.9, "USD", 2640.9)
    assert quote["market_time"].startswith("2026-12-24T")
    assert quote["history"][0]["close"] == 3071.25


@pytest.mark.parametrize("text", ["{}", "not json", page(last=0), page(last=None)])
def test_parse_rejects_unusable_pages(text):
    with pytest.raises(ScrapeError):
        parse(text)


def test_repeated_fetches_do_not_duplicate_days():
    data = empty()
    store.record_success(data, "aluminium", INFO, parse(page()), NOW)
    store.record_success(data, "aluminium", INFO, parse(page(last=2610)), NOW)
    history = data["materials"]["aluminium"]["history"]
    assert len(history) == len({row["date"] for row in history}) == 2
    assert len(data["fetch_log"]) == 2


def test_unpublished_day_follows_the_latest_price():
    data = empty()
    for last in (2602.9, 2610):
        store.record_success(data, "aluminium", INFO, parse(page(last=last)), NOW)
    assert data["materials"]["aluminium"]["history"][-1]["close"] == 2610


def test_failure_keeps_last_good_price():
    data = empty()
    store.record_success(data, "aluminium", INFO, parse(page()), NOW)
    store.record_failure(data, "aluminium", INFO, "timeout", NOW + timedelta(hours=1))
    material = data["materials"]["aluminium"]
    assert material["last"] == 2602.9
    assert material["fetched_at"] == NOW.isoformat()
    assert material["error"] == "timeout"


def test_stale_detection():
    assert not store.is_stale({"market_time": "2026-12-24T18:26:50+00:00"}, NOW)
    assert store.is_stale({"market_time": "2025-03-07T05:00:00+00:00"}, NOW)


@pytest.mark.parametrize("language", excel.TEXT)
def test_excel_has_real_numbers(tmp_path, language):
    data = empty()
    store.record_success(data, "aluminium", INFO, parse(page()), NOW)
    store.record_failure(data, "pvc", INFO, "never fetched", NOW)
    excel.build(data, language, tmp_path / "x.xlsx")
    book = load_workbook(tmp_path / "x.xlsx")
    assert len(book.sheetnames) == 4
    assert book.worksheets[0]["C2"].value == 2602.9


def test_translations_are_complete():
    keys = [set(text) for text in excel.TEXT.values()]
    assert keys[0] == keys[1] == keys[2]
