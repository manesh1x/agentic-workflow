import io

import pytest

from digest import sources
from tests.test_agent import FEED, SERIES_CSV


def test_headlines_have_a_title_a_date_and_a_clean_link(monkeypatch):
    monkeypatch.setattr(sources, "download", lambda url, headers=None: FEED)
    assert sources.headlines("fed", limit=1) == [
        {"source": "fed", "title": "Fed holds rates", "date": "Wed, 23 Dec 2026 14:00:00 GMT", "link": "https://example.com/a"}
    ]


def test_an_empty_feed_is_an_error(monkeypatch):
    monkeypatch.setattr(sources, "download", lambda url, headers=None: b"<html>blocked</html>")
    with pytest.raises(ValueError, match="No headlines"):
        sources.headlines("fed")


def test_missing_readings_are_skipped(monkeypatch):
    monkeypatch.setattr(sources, "download", lambda url, headers=None: SERIES_CSV)
    assert sources.readings("unemployment") == [["2026-09-01", 4.3], ["2026-11-01", 4.4]]


def test_each_site_gets_the_headers_it_accepts(monkeypatch):
    seen = {}

    def fake_urlopen(request, timeout):
        is_fred = "fred" in request.full_url
        seen["fred" if is_fred else "feed"] = request.get_header("User-agent")
        return io.BytesIO(SERIES_CSV if is_fred else FEED)

    monkeypatch.setattr(sources.urllib.request, "urlopen", fake_urlopen)
    sources.headlines("fed")
    sources.readings("unemployment")
    assert seen == {"feed": "market-digest/1.0", "fred": None}  # None means Python's default
