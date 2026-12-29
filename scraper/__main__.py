"""Command line entry point.

python -m scraper            fetch prices, then build the site's data files
python -m scraper --build    only rebuild the site's data files
"""

import argparse
import logging
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from selenium.common.exceptions import WebDriverException

from . import investing, report, store
from .materials import MATERIALS

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "prices.json"
SITE_DATA = ROOT / "site" / "data"


def update(data):
    """Fetch every material and return the number of failures. One must not stop the others."""
    failures = 0
    for key, info in MATERIALS.items():
        now = datetime.now(UTC).replace(microsecond=0)
        try:
            quote = fetch_one(info["source_url"])
            store.record_success(data, key, info, quote, now)
            logging.info("%s: %s %s", key, quote["last"], quote["currency"])
        except (investing.ScrapeError, WebDriverException) as error:
            failures += 1
            store.record_failure(data, key, info, error, now)
            logging.error("%s: %s", key, error)
        data["last_run"] = now.isoformat()
    return failures


def fetch_one(source_url):
    """Fetch one material in its own browser."""
    # A new browser per material: in a shared one, the second page never got
    # past the site's "Just a moment..." check on GitHub's servers.
    browser = investing.open_browser()
    try:
        return investing.fetch(browser, source_url)
    finally:
        browser.quit()


def build(data):
    """Write the files that the web page loads."""
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DATABASE, SITE_DATA / "prices.json")
    for language in report.TEXT:
        report.build(data, language, SITE_DATA / f"material-prices-{language}.xlsx")


def main():
    parser = argparse.ArgumentParser(prog="python -m scraper", description="Track material prices.")
    parser.add_argument("--build", action="store_true", help="only rebuild the site's data files")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    data = store.load(DATABASE)
    failures = 0
    if not arguments.build:
        failures = update(data)
        store.save(DATABASE, data)
    build(data)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
