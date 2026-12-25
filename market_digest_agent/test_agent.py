"""Tests for the market digest agent. They use fake data, so they need no API key or internet.

Run them with:  python -m pytest
"""

import io
from types import SimpleNamespace

import pytest

import agent

FEED = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Test</title>
<item><title>Fed holds rates</title><link>https://example.com/a</link><pubDate>Wed, 23 Dec 2026 14:00:00 GMT</pubDate></item>
<item><title>Jobs report due</title><link>https://example.com/b</link></item>
</channel></rss>"""

SERIES_CSV = b"observation_date,UNRATE\n2026-09-01,4.3\n2026-10-01,.\n2026-11-01,4.4\n"


def tool_call(name, tool_input, call_id="t1"):
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=tool_input)


def reply(stop_reason, *blocks):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks))


class FakeClient:
    """Stands in for the real API: returns prepared replies and records each request."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        self.messages = self

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.replies.pop(0)


def test_headlines_include_title_date_and_link(monkeypatch):
    monkeypatch.setattr(agent, "download", lambda url, headers=None: FEED)
    result = agent.get_headlines("fed", limit=1)
    assert "Fed holds rates" in result
    assert "23 Dec 2026" in result
    assert "https://example.com/a" in result
    assert "Jobs report due" not in result


def test_empty_feed_is_an_error(monkeypatch):
    monkeypatch.setattr(agent, "download", lambda url, headers=None: b"<html>blocked</html>")
    with pytest.raises(ValueError, match="No headlines"):
        agent.get_headlines("fed")


def test_indicator_skips_missing_readings(monkeypatch):
    monkeypatch.setattr(agent, "download", lambda url, headers=None: SERIES_CSV)
    result = agent.get_indicator("unemployment")
    assert "2026-11-01: 4.4" in result
    assert "2026-10-01" not in result


def test_failed_tool_is_reported_to_the_model(monkeypatch):
    def broken(url, headers=None):
        raise TimeoutError("site did not answer")

    monkeypatch.setattr(agent, "download", broken)
    result = agent.run_tool(tool_call("get_indicator", {"name": "cpi"}))
    assert result["is_error"] is True
    assert "site did not answer" in result["content"]


def test_unknown_names_are_reported_not_raised():
    assert agent.run_tool(tool_call("get_indicator", {"name": "gold"}))["is_error"] is True
    assert agent.run_tool(tool_call("place_trade", {}))["is_error"] is True


def test_agent_runs_tools_then_returns_the_digest(monkeypatch):
    monkeypatch.setattr(agent, "download", lambda url, headers=None: SERIES_CSV)
    client = FakeClient([
        reply("tool_use",
              tool_call("get_indicator", {"name": "unemployment"}, "t1"),
              tool_call("get_indicator", {"name": "cpi"}, "t2")),
        reply("end_turn", SimpleNamespace(type="text", text="# Digest")),
    ])
    assert agent.run_agent(client, "2026-12-25") == "# Digest"
    results = client.requests[1]["messages"][-1]
    assert results["role"] == "user"
    assert [r["tool_use_id"] for r in results["content"]] == ["t1", "t2"]


def test_agent_stops_after_max_turns(monkeypatch):
    monkeypatch.setattr(agent, "download", lambda url, headers=None: SERIES_CSV)
    call = reply("tool_use", tool_call("get_indicator", {"name": "cpi"}))
    client = FakeClient([call] * agent.MAX_TURNS)
    with pytest.raises(RuntimeError, match="turns"):
        agent.run_agent(client, "2026-12-25")


def test_cut_off_reply_is_not_saved_as_a_digest():
    client = FakeClient([reply("max_tokens", SimpleNamespace(type="text", text="half a dig"))])
    with pytest.raises(RuntimeError, match="max_tokens"):
        agent.run_agent(client, "2026-12-25")


def test_feeds_and_fred_get_the_headers_they_accept(monkeypatch):
    agents = {}

    def fake_urlopen(request, timeout):
        is_fred = "fred" in request.full_url
        agents["fred" if is_fred else "feed"] = request.get_header("User-agent")
        return io.BytesIO(SERIES_CSV if is_fred else FEED)

    monkeypatch.setattr(agent.urllib.request, "urlopen", fake_urlopen)
    agent.get_headlines("fed")
    agent.get_indicator("unemployment")
    assert agents == {"feed": "market-digest/1.0", "fred": None}  # None means Python's default
