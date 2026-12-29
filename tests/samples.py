"""Sample data shared by the tests."""

import json
from datetime import UTC, datetime

NOW = datetime(2026, 12, 29, 6, 0, tzinfo=UTC)
INFO = {"symbol": "MAL3", "unit": "t", "source_url": "https://example.com"}


def page(**price):
    """The JSON embedded in an investing.com page, with some price fields replaced."""
    quote = {
        "last": 2602.9,
        "change": -38,
        "changePcr": -1.44,
        "open": 2624.45,
        "high": 2651.5,
        "low": 2600,
        "currency": "USD",
        "lastUpdateTime": "1798136810000",
        **price,
    }
    candles = [{"time": 1793232000000, "open": 3066.8, "high": 3089, "low": 3047, "close": 3071.25}]
    state = {
        "commodityStore": {"instrument": {"price": quote}},
        "historicalDataStore": {"candles": candles},
    }
    return json.dumps({"props": {"pageProps": {"state": state}}})


def empty():
    """A database with nothing in it."""
    return {"last_run": None, "materials": {}, "fetch_log": []}
