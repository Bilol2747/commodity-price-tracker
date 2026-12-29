# Aluminium and PVC price tracker

A web page that tracks the daily prices of two materials from investing.com and exports them to Excel.
Test task prepared for AKFA. This is not an official AKFA website; the logo belongs to AKFA.

**Live site: https://bilol2747.github.io/commodity-price-tracker/**

| Material                 | Symbol | Source                                                |
| ------------------------ | ------ | ----------------------------------------------------- |
| Aluminium                | MAL3   | https://www.investing.com/commodities/aluminum        |
| Polyvinyl chloride (PVC) | DPVc1  | https://www.investing.com/commodities/pvc-com-futures |

## What it does

- Shows the current price, daily change, and both the time of the price and the time it was fetched.
- **Download as Excel**: a summary with a chart, and the daily prices of each material.
- **Overview**: click a material to see its chart and the change, high, low and average for the chosen period.
- **Daily prices**: the full table for each material.
- **Guide**: what every figure means and where it comes from.
- Uzbek, Russian and English, for both the page and the Excel file. Light and dark themes, works on phones.

## How it works

```
cron-job.org (every hour) starts the GitHub Actions workflow
  └─ python -m scraper
       ├─ Selenium opens each page and reads the JSON embedded in it
       ├─ data/prices.json   price history, committed to this repository
       └─ site/data/         JSON and Excel files for the page
  └─ GitHub Pages publishes site/
```

```
scraper/
  __main__.py       command line entry point
  materials.py      list of tracked materials
  investing.py      opens the pages and extracts the prices
  store.py          merges new prices into the history
  report/           builds the Excel workbook: sheets, chart, styles, translations
site/
  index.html        the page
  styles.css
  js/               plain JavaScript modules, no framework or build step
tests/              tests for parsing, the history and the workbook
data/prices.json    price history
.github/workflows/  fetches, commits and deploys on every run
```

## Things worth knowing

- **The PVC price is old at the source.** Investing.com has published no new DPVc1 price since 7 March 2025. The page and the Excel file say so instead of presenting it as current. If the source resumes, new prices appear automatically.
- **Chrome runs with a normal window.** Investing.com answers 403 to headless Chrome, so on the server it runs under a virtual screen (`xvfb`).
- **Each material gets a new browser.** In a shared one, the second page never got past the site's "Just a moment..." check on GitHub's servers.
- **A failed fetch does not break the page.** Each material is retried three times. If it still fails, the last good price stays, marked as such, and the workflow run is reported as failed.
- **An outside timer starts the hourly run.** GitHub's own schedule did not start on time when this was set up, so [cron-job.org](https://cron-job.org) calls the workflow through the GitHub API at minute 47. Its token can only access Actions in this repository and is not stored in the code. GitHub's schedule (minute 17) stays as a backup.

## Run it locally

Requires Python 3.12+ and Google Chrome.

```
pip install -r requirements-dev.txt
python -m scraper                      # fetch prices and build the data files
python -m http.server 8000 -d site     # open http://localhost:8000
python -m pytest                       # run the tests
ruff check . && ruff format --check .  # check the Python code style
```
