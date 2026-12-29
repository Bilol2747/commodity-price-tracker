"""Reads quotes from investing.com.

Every investing.com page embeds its data as JSON in <script id="__NEXT_DATA__">.
Reading that JSON is more stable than CSS selectors, which change with the design.
The "-historical-data" page holds both the current quote and the recent daily prices,
so one page load per material is enough.
"""

import json
import logging
import time
from datetime import UTC, datetime

from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)

ATTEMPTS = 3
PAGE_TIMEOUT = 45
READY_TIMEOUT = 25  # the site may show a "Just a moment..." check before the page
READ_JSON = "const e = document.getElementById('__NEXT_DATA__'); return e && e.textContent;"


class ScrapeError(Exception):
    """The page did not contain a usable quote."""


def open_browser():
    """Start Chrome with a visible window."""
    # investing.com answers 403 to headless Chrome, so a normal window is used.
    # On a server without a screen, run under xvfb (see the GitHub workflow).
    options = webdriver.ChromeOptions()
    options.page_load_strategy = "eager"  # the JSON is in the HTML, no need to wait for ads
    options.add_argument("--window-size=1366,900")
    options.add_argument("--lang=en-US")
    browser = webdriver.Chrome(options=options)
    browser.set_page_load_timeout(PAGE_TIMEOUT)
    return browser


def fetch(browser, source_url):
    """Return the quote and daily history for one material, retrying on failure."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            browser.get(source_url + "-historical-data")
            text = WebDriverWait(browser, READY_TIMEOUT).until(
                lambda b: b.execute_script(READ_JSON)
            )
            return parse(text)
        except Exception as error:
            log.warning(
                "%s: attempt %d/%d failed: %s, page title %r",
                source_url,
                attempt,
                ATTEMPTS,
                type(error).__name__,
                browser.title,
            )
            if attempt == ATTEMPTS:
                raise ScrapeError(
                    f"{type(error).__name__} (page title: {browser.title!r})"
                ) from error
            time.sleep(5 * attempt)


def parse(next_data):
    """Turn the page's embedded JSON into the fields we store."""
    try:
        state = json.loads(next_data)["props"]["pageProps"]["state"]
        instrument = state["commodityStore"]["instrument"]
        price = instrument["price"]
        last, change = float(price["last"]), float(price["change"])
        market_time = _utc(price["lastUpdateTime"])
        currency = price["currency"]
    except (KeyError, TypeError, ValueError) as error:
        raise ScrapeError(f"unexpected page structure: {error!r}") from error
    if last <= 0:
        raise ScrapeError(f"implausible price: {last}")

    return {
        "last": last,
        "change": change,
        "change_pct": price.get("changePcr"),
        "previous_close": round(last - change, 4),
        "open": price.get("open"),
        "high": price.get("high"),
        "low": price.get("low"),
        "currency": currency,
        "market_time": market_time.isoformat(),
        "history": [
            {
                "date": _utc(candle["time"]).date().isoformat(),
                "open": candle["open"],
                "high": candle["high"],
                "low": candle["low"],
                "close": candle["close"],
            }
            for candle in state.get("historicalDataStore", {}).get("candles") or []
        ],
    }


def _utc(milliseconds):
    return datetime.fromtimestamp(int(milliseconds) / 1000, tz=UTC)
