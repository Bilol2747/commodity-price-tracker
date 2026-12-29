"""python -m scraper            fetch prices, then build the site's data files
python -m scraper --build    only rebuild the site's data files"""

import logging
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from selenium.common.exceptions import WebDriverException

from . import excel, investing, store
from .materials import MATERIALS

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "prices.json"
SITE_DATA = ROOT / "site" / "data"


def update(data):
    """Fetch every material. One failing must not stop the others."""
    failures = 0
    browser = investing.open_browser()
    try:
        for key, info in MATERIALS.items():
            now = datetime.now(timezone.utc).replace(microsecond=0)
            try:
                quote = investing.fetch(browser, info["source_url"])
                store.record_success(data, key, info, quote, now)
                logging.info("%s: %s %s", key, quote["last"], quote["currency"])
            except investing.ScrapeError as error:
                failures += 1
                store.record_failure(data, key, info, error, now)
                logging.error("%s: %s", key, error)
            data["last_run"] = now.isoformat()
    finally:
        browser.quit()
    return failures


def build(data):
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DATABASE, SITE_DATA / "prices.json")
    for language in excel.TEXT:
        excel.build(data, language, SITE_DATA / f"material-prices-{language}.xlsx")


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    data = store.load(DATABASE)
    failures = 0
    if "--build" not in sys.argv:
        try:
            failures = update(data)
        except WebDriverException:  # Chrome did not start: still build from the last good prices
            logging.exception("Chrome could not be used")
            failures = len(MATERIALS)
        store.save(DATABASE, data)
    build(data)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
