"""Tests for the agent loop. They use a pretend model, so they need no API key or internet."""

from types import SimpleNamespace

import pytest

from digest import agent, demo, sources

FEED = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Test</title>
<item><title>Fed holds rates</title><link>https://example.com/a?utm=1</link><pubDate>Wed, 23 Dec 2026 14:00:00 GMT</pubDate></item>
<item><title>Jobs report due</title><link>https://example.com/b</link></item>
</channel></rss>"""
SERIES_CSV = b"observation_date,UNRATE\n2026-09-01,4.3\n2026-10-01,.\n2026-11-01,4.4\n"


def say(text, stop="end_turn"):
    return stop, [SimpleNamespace(type="text", text=text)]


def ask(tool, **given):
    return "tool_use", [SimpleNamespace(type="tool_use", id="1", name=tool, input=given)]


class PretendModel:
    def __init__(self, *replies):
        self.replies, self.requests, self.messages = list(replies), [], self

    def create(self, **request):
        self.requests.append([dict(m) for m in request["messages"]])
        stop, content = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return SimpleNamespace(stop_reason=stop, content=content)


@pytest.fixture(autouse=True)
def fake_unemployment(monkeypatch):
    monkeypatch.setattr(sources, "readings", lambda name: [["2026-10-01", 4.1], ["2026-11-01", 4.0]])


def test_a_wrong_number_is_sent_back_and_fixed():
    wrong, right = say("Unemployment was 4.7% in November."), say("Unemployment was 4.0% in November.")
    model = PretendModel(ask("get_indicator", name="unemployment"), wrong, right)
    run = agent.write_digest(model, "2026-12-25")
    assert run.digest == "Unemployment was 4.0% in November." and run.problems == []
    complaint = model.requests[2][-1]["content"]
    assert '"4.7%"' in complaint and "No reading or change matches" in complaint
    assert [s["kind"] for s in run.steps] == ["tool", "draft", "draft"]


def test_a_stubborn_model_gets_a_warning_label():
    model = PretendModel(ask("get_indicator", name="unemployment"), say("Unemployment was 4.7% in November."))
    run = agent.write_digest(model, "2026-12-25")
    assert len([s for s in run.steps if s["kind"] == "draft"]) == 1 + agent.MAX_REWRITES
    assert agent.with_warning(run).startswith("> **Not verified.**")


def test_numbers_from_a_failed_tool_are_not_evidence(monkeypatch):
    def broken(name):
        raise TimeoutError("site did not answer")

    monkeypatch.setattr(sources, "readings", broken)
    model = PretendModel(ask("get_indicator", name="unemployment"), say("Unemployment was 4.0% in November."))
    run = agent.write_digest(model, "2026-12-25")
    result = model.requests[1][-1]["content"][0]
    assert result["is_error"] and "site did not answer" in result["content"]
    assert run.problems  # the number happens to be right, but nothing the tools returned says so


def test_unknown_tools_are_refused():
    run = agent.Run()
    call = SimpleNamespace(id="1", name="place_trade", input={})
    assert agent.use_tool(call, run)["is_error"] and run.evidence == {"series": {}, "headlines": []}


def test_a_loop_that_never_ends_is_stopped():
    with pytest.raises(RuntimeError, match="turns"):
        agent.write_digest(PretendModel(ask("get_indicator", name="unemployment")), "2026-12-25")


def test_a_cut_off_reply_is_not_a_digest():
    with pytest.raises(RuntimeError, match="max_tokens"):
        agent.write_digest(PretendModel(say("half a dig", stop="max_tokens")), "2026-12-25")


def test_the_demo_catches_both_planted_mistakes(monkeypatch):
    evidence, good = demo.saved()
    monkeypatch.setattr(sources, "readings", None)  # restored after the test, since the demo replaces both
    monkeypatch.setattr(sources, "headlines", None)
    demo.use_saved_data(evidence)
    run = agent.write_digest(demo.ScriptedModel(good), "2026-12-24")
    drafts = [s for s in run.steps if s["kind"] == "draft"]
    assert [len(d["problems"]) for d in drafts] == [2, 0] and run.digest == good
