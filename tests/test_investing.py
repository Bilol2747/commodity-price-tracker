import pytest

from scraper.investing import ScrapeError, parse

from .samples import page


def test_parse_reads_quote_and_history():
    quote = parse(page())
    assert (quote["last"], quote["currency"], quote["previous_close"]) == (2602.9, "USD", 2640.9)
    assert quote["market_time"].startswith("2026-12-24T")
    assert quote["history"][0]["close"] == 3071.25


@pytest.mark.parametrize("text", ["{}", "not json", page(last=0), page(last=None)])
def test_parse_rejects_unusable_pages(text):
    with pytest.raises(ScrapeError):
        parse(text)
