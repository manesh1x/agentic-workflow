# Market digest agent

A small AI agent in Python. It reads Federal Reserve, CNBC and MarketWatch headlines, pulls economic data from FRED, and writes a one-page market digest to the `digests` folder.

It reports facts with sources. It doesn't trade or tell you what to buy.

## Set up

You need Python 3.10 or newer.

1. Install the packages:

   ```
   python -m pip install -r requirements.txt
   ```

2. Create an API key at https://platform.claude.com. API use is billed separately from a Claude plan, so set a monthly spend limit there first.

3. Give your terminal the key. Never paste it into the code or upload it to GitHub.

   Mac or Linux:

   ```
   export ANTHROPIC_API_KEY="your-key"
   ```

   Windows PowerShell:

   ```
   $env:ANTHROPIC_API_KEY="your-key"
   ```

## Run

```
python agent.py
```

## Test

The tests use fake data, so they cost nothing and need no key:

```
python -m pytest
```

## How it works

Read `agent.py` from the bottom up:

1. `main` checks for your key, runs the agent and saves the digest.
2. `run_agent` is the loop. It sends the conversation to the model. If the model asks for tools, it runs them, adds the results and goes around again. If the model is finished, it returns the digest.
3. `run_tool` runs one tool. If the tool fails, it sends the error to the model instead of crashing.
4. `get_headlines` and `get_indicator` are the tools. They are ordinary functions.
5. `TOOLS` describes those functions to the model, so it knows what it can ask for.

`MAX_TURNS` stops the loop if the model never finishes.

## Good first changes

- Add a FRED series, such as `ICSA` for weekly jobless claims. It takes one line in `SERIES`.
- Add a feed to `FEEDS`.
- Add a tool that reads yesterday's digest, so today's can say what changed.
- Write the test first each time, then make it pass.
