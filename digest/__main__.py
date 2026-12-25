"""python -m digest [run | demo | grade | check DIGEST.md DATA.json | page]"""

import json
import os
import sys
from datetime import date
from pathlib import Path

from . import agent, check, demo, grade


def report(run):
    for step in run.steps:
        if step["kind"] != "draft":
            print(f"  {step['text']}")
            continue
        found = step["problems"]
        print(f"\n  draft: {len(step['text'].split())} words, {len(found)} problem{'' if len(found) == 1 else 's'}")
        for p in found:
            print(f'    line {p["line"]}, "{p["quote"]}": {p["note"]}')


def main(command="run", *rest):
    if command == "run":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            sys.exit("Set ANTHROPIC_API_KEY first, or try: python -m digest demo")
        import anthropic

        today = date.today().isoformat()
        run = agent.write_digest(anthropic.Anthropic(), today)
        report(run)
        folder = Path("digests")
        folder.mkdir(exist_ok=True)
        (folder / f"{today}.md").write_text(agent.with_warning(run), encoding="utf-8")
        (folder / f"{today}.json").write_text(json.dumps(run.evidence, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nSaved digests/{today}.md and the data behind it")

    elif command == "demo":
        evidence, good = demo.saved()
        demo.use_saved_data(evidence)
        report(agent.write_digest(demo.ScriptedModel(good), "2026-12-24"))
        print("\nReal data from December 24, 2026. The model's replies were written ahead of time.")

    elif command == "grade":
        evidence, _ = demo.saved()
        caught, alarms = grade.grade(evidence)
        for name, share in caught.items():
            print(f"{name:32} {share:5.1f}% caught")
        print(f"{'True sentences wrongly flagged':32} {alarms:5.1f}%")
        hard = demo.hard()
        missed, flagged = grade.grade_hard(evidence, hard)
        print(f"\nHard sentences: caught {len(hard['false']) - len(missed)} of {len(hard['false'])} false, "
              f"wrongly flagged {len(flagged)} of {len(hard['true'])} true")
        for sentence in missed:
            print(f"  missed   {sentence}")
        for sentence in flagged:
            print(f"  flagged  {sentence}")

    elif command == "check" and len(rest) == 2:
        found = check.problems(Path(rest[0]).read_text(encoding="utf-8"), json.loads(Path(rest[1]).read_text(encoding="utf-8")))
        for p in found:
            print(f'line {p.line}, "{p.quote}": {p.note}')
        print(f"{len(found)} problems" if found else "Everything checks out")
        sys.exit(bool(found))

    elif command == "page":
        evidence, good = demo.saved()
        demo.use_saved_data(evidence)
        run = agent.write_digest(demo.ScriptedModel(good), "2026-12-24")
        caught, alarms = grade.grade(evidence)
        hard = demo.hard()
        missed, flagged = grade.grade_hard(evidence, hard)
        data = {"evidence": evidence, "digest": good, "steps": run.steps, "caught": caught, "alarms": alarms,
                "hard": {"missed": missed, "flagged": flagged, "false": len(hard["false"]), "true": len(hard["true"])}}
        Path("docs/data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print("Wrote docs/data.json")

    else:
        sys.exit(__doc__)


main(*sys.argv[1:])
