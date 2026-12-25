"""Where the facts come from. Each function returns data, and an error if the source fails."""

import csv
import io
import urllib.request

import feedparser

FEEDS = {
    "fed": "https://www.federalreserve.gov/feeds/press_all.xml",
    "economy": "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    "markets": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
}

# Name -> series ID at FRED, the St. Louis Fed's free database.
SERIES = {
    "cpi": "CPIAUCSL",
    "unemployment": "UNRATE",
    "consumer_spending": "PCE",
    "consumer_sentiment": "UMCSENT",
    "fed_funds_rate": "DFF",
    "treasury_2y": "DGS2",
    "treasury_10y": "DGS10",
}

# The Fed and CNBC refuse Python's default User-Agent, and FRED never answers this one.
FEED_HEADERS = {"User-Agent": "market-digest/1.0"}


def download(url, headers=None):
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def headlines(source, limit=8):
    entries = feedparser.parse(download(FEEDS[source], FEED_HEADERS)).entries
    if not entries:
        raise ValueError(f"No headlines came back from the {source} feed")
    return [
        {
            "source": source,
            "title": entry.get("title", "Untitled"),
            "date": entry.get("published", "no date"),
            "link": entry.get("link", "").split("?")[0],
        }
        for entry in entries[: min(limit, 15)]
    ]


def readings(name):
    """The 13 most recent readings, oldest first. For monthly data that reaches back a year."""
    text = download(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={SERIES[name]}").decode()
    rows = list(csv.reader(io.StringIO(text)))[1:]  # the first row is the header
    return [[day, float(value)] for day, value in rows if value not in ("", ".")][-13:]
