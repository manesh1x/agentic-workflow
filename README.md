![agentic-workflow](docs/header.png)

[![tests](https://github.com/manesh1x/agentic-workflow/actions/workflows/test.yml/badge.svg)](https://github.com/manesh1x/agentic-workflow/actions/workflows/test.yml)

AI agents that do four of my chores, and a program that checks their facts. The interesting part is the checker. When an agent writes my market digest, a program with no AI in it compares every number, date, direction and link with the data the agent looked up. Anything that doesn't match goes back to be fixed.

**[Try to sneak a wrong number past it](https://manesh1x.github.io/agentic-workflow/)**

## How well does the checker work?

| Easy test: true sentences with one thing broken | Caught |
|---|---|
| One digit changed | 100% |
| Right number, wrong date | 100% |
| Right number, wrong indicator | 100% |
| Rose and fell swapped | 100% |

That is 2,000 of each, with no true sentences wrongly flagged. **It is also a test it can't fail**, because the sentences follow patterns the checker was built for. So there is a second one: 40 trickier sentences, written before the checker was run on any of them.

| Hard test | |
|---|---|
| False sentences caught | 9 of 20 |
| True sentences wrongly flagged | 3 of 20 |

It misses anything that needs reasoning. "Consumer spending rose 0.4% in November, the fastest pace in a year" gets through, because the number is right and the claim about it isn't. `python -m digest grade` lists every miss.

## How it works

```mermaid
flowchart LR
    M[Model] -- asks --> T[Tools<br/>Fed, CNBC, MarketWatch, FRED]
    T -- results --> M
    T -- the same results --> E[(Evidence)]
    M --> D[Draft] --> C{Checker<br/>no AI}
    E --> C
    C -- doesn't match --> M
    C -- matches --> S[Saved, with<br/>its evidence]
```

- **The model never grades its own work.** The checker sees only the draft and what the tools returned.
- **A number needs an owner.** 5.02% might be a real yield, but not in a sentence about unemployment, and not with last month's date.
- **Two tries, then a warning.** If a digest still has problems after two rewrites, it is saved with "Not verified" at the top and the list of what is wrong.
- **Headlines can't give orders.** They are data to quote. If one says to tell readers to buy something and the model obeys, the checker flags the advice.

## The four chores

| Chore | When (Central) | What it may do |
|---|---|---|
| Application tracking | Daily, 6:40 AM | Read email, update a Google Sheet |
| Market digest | Weekdays, 7:17 AM | Read public data, write a page |
| Firm outreach | Sundays, 6:47 PM | Research five firms, leave email drafts |
| Morning brief | Daily, 8 AM | Built separately in Claude, so it isn't here |

No agent can send an email, submit a form, spend money or place a trade. The scheduled versions run in Claude, from the prompts in `scheduled-tasks/`. The Python version of the digest, in `digest/`, is the one with the checker.

## Run it

```bash
pip install -e ".[dev]"
python -m digest demo      # watch a run with saved data, no key needed
python -m digest grade     # both tests above
python -m digest check data/2026-12-24.md data/2026-12-24.json
pytest                     # needs node, to check the web page too
```

For a live digest, create a key at [platform.claude.com](https://platform.claude.com), set `ANTHROPIC_API_KEY`, and run `python -m digest`. API use is billed separately from a Claude plan, so set a spend limit first.

To set up the other chores, make a Google Sheet with the headers in `tracker/`, replace each `YOUR_...` in `scheduled-tasks/` and `skills/`, and create a scheduled task in Claude from each prompt.

## Decisions worth explaining

- **Plain rules, not a second AI.** A model checking a model can make the same mistake twice. These rules make different mistakes, and I can read why each one fired.
- **The checker exists twice,** in Python for the agent and JavaScript for the web page. A test runs hundreds of sentences through both and fails if a single verdict differs.
- **A failed tool leaves no evidence.** If the unemployment data doesn't load and the model writes the right number from memory, it still gets flagged.

## Limits

- It knows seven economic series. A number about anything else is flagged, even if it is true.
- The demo's drafts were written ahead of time, with two mistakes planted in the first.
- The rules expect plain sentences. Clever phrasing causes false alarms.

For learning, not investment advice. Built with Claude as a coding assistant.
