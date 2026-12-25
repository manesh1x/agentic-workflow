"""A run you can watch without an API key.

The data is real, saved on December 24, 2026. The model's two replies were written ahead of
time, with two mistakes left in the first one, to show what the checker does with them.
"""

import json
from pathlib import Path
from types import SimpleNamespace

from . import sources

DATA = Path(__file__).parent.parent / "data"


def saved():
    evidence = json.loads((DATA / "2026-12-24.json").read_text(encoding="utf-8"))
    digest = (DATA / "2026-12-24.md").read_text(encoding="utf-8")
    return evidence, digest


def hard():
    return json.loads((DATA / "hard.json").read_text(encoding="utf-8"))


class ScriptedModel:
    """Stands in for the real model: asks for every tool, then sends a flawed draft, then a good one."""

    def __init__(self, good):
        flawed = good.replace("rose 0.4% in November", "rose 0.6% in November").replace("up 3.7%", "down 3.7%")
        tools = [("get_headlines", {"source": s}) for s in sources.FEEDS] + [("get_indicator", {"name": n}) for n in sources.SERIES]
        self.replies = [
            ("tool_use", [SimpleNamespace(type="tool_use", id=str(i), name=n, input=arg) for i, (n, arg) in enumerate(tools)]),
            ("end_turn", [SimpleNamespace(type="text", text=flawed)]),
            ("end_turn", [SimpleNamespace(type="text", text=good)]),
        ]
        self.messages = self

    def create(self, **request):
        stop, content = self.replies.pop(0)
        return SimpleNamespace(stop_reason=stop, content=content)


def use_saved_data(evidence):
    """Point the tools at the saved data instead of the internet."""
    sources.readings = lambda name: evidence["series"][name]
    sources.headlines = lambda source, limit=8: [h for h in evidence["headlines"] if h["source"] == source][:limit]
