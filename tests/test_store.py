from datetime import timedelta

from scraper import store
from scraper.investing import parse

from .samples import INFO, NOW, empty, page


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
