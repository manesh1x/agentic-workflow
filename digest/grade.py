"""How good is the checker?

The easy test writes thousands of true sentences from the saved data, breaks each one, and sees
if the checker notices. The hard test uses 40 trickier sentences, half of them false, written
before the checker was run on any of them.
"""

import random

from .check import NAMES, PERCENTS, problems, show

LABELS = {
    "cpi": "Consumer prices (CPI)",
    "unemployment": "Unemployment",
    "consumer_spending": "Consumer spending",
    "consumer_sentiment": "Consumer sentiment",
    "fed_funds_rate": "The federal funds rate",
    "treasury_2y": "The 2-year Treasury yield",
    "treasury_10y": "The 10-year Treasury yield",
}
FULL = {"Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "Jun": "June", "Jul": "July", "Aug": "August",
        "Sep": "September", "Oct": "October", "Nov": "November", "Dec": "December"}


def say(date, monthly):
    text = show(date, monthly)
    return FULL.get(text[:3], text[:3]) + text[3:]


def level(name, value):
    if name in PERCENTS:
        return f"{value:.2f}%" if name.startswith(("treasury", "fed")) else f"{value:.1f}%"
    return f"${value / 1000:.1f} trillion" if name == "consumer_spending" else f"{value:.1f}"


def true_line(pick, series):
    """One true sentence, as parts, so a mistake can be put into any of them."""
    name = pick.choice(list(series))
    rows = series[name]
    monthly = rows[0][0].endswith("-01") and rows[1][0].endswith("-01")
    i = pick.randrange(1, len(rows))
    (then, before), (date, value) = rows[i - 1], rows[i]
    moved = "rose" if value > before else "fell"
    parts = {"name": name, "i": i, "label": LABELS[name], "verb": "was", "number": level(name, value), "when": say(date, monthly), "end": ""}
    if value != before and pick.random() < 0.6:
        change = abs(value - before)
        size = f"{change:.2f} points" if name in PERCENTS else f"{change / before * 100:.1f}%"
        if pick.random() < 0.5 and float(size.split()[0].rstrip("%")) > 0:
            parts.update(verb=moved, number=size)
        else:
            parts.update(verb=f"{moved} to", end=f" from {level(name, before)} in {say(then, monthly)}")
    return parts


def is_true(parts, series):
    """Whether the broken sentence happens to be right anyway, which would make it no mistake at all."""
    name = parts["name"]
    rows = series[name]
    for i, (date, value) in enumerate(rows):
        if say(date, "," not in parts["when"]) != parts["when"]:
            continue
        if parts["verb"] not in ("rose", "fell"):
            return parts["number"] == level(name, value)
        if i == 0:
            return False
        change = value - rows[i - 1][1]
        sizes = {f"{abs(change):.2f} points"} if name in PERCENTS else {f"{abs(change):.2f} points", f"{abs(change) / rows[i - 1][1] * 100:.1f}%"}
        return parts["number"] in sizes and parts["verb"] == ("rose" if change > 0 else "fell")
    return False


def text_of(parts):
    return f"- {parts['label']} {parts['verb']} {parts['number']} in {parts['when']}{parts['end']}."


def wrong_digit(pick, parts, series):
    spots = [i for i, c in enumerate(parts["number"]) if c.isdigit()]
    i = pick.choice(spots)
    new = pick.choice([d for d in "0123456789" if d != parts["number"][i]])
    return {**parts, "number": parts["number"][:i] + new + parts["number"][i + 1 :]}


def wrong_date(pick, parts, series):
    rows = series[parts["name"]]
    other = pick.choice([d for i, (d, _) in enumerate(rows) if i != parts["i"]])
    return {**parts, "when": say(other, parts["when"].count(",") == 0)}


def wrong_name(pick, parts, series):
    name = pick.choice([n for n in series if n != parts["name"]])
    return {**parts, "name": name, "label": LABELS[name]}


def wrong_way(pick, parts, series):
    if "rose" not in parts["verb"] and "fell" not in parts["verb"]:
        return None
    return {**parts, "verb": parts["verb"].replace("rose", "FELL").replace("fell", "rose").replace("FELL", "fell")}


MISTAKES = {
    "One digit changed": wrong_digit,
    "Right number, wrong date": wrong_date,
    "Right number, wrong indicator": wrong_name,
    "Rose and fell swapped": wrong_way,
}


def grade(evidence, tries=2000, seed=1):
    """Returns the percent of each kind of mistake caught, and of true sentences wrongly flagged."""
    pick, series = random.Random(seed), evidence["series"]
    nothing = {**evidence, "headlines": []}
    results = {}
    for name, mistake in MISTAKES.items():
        caught = made = 0
        while made < tries:
            broken = mistake(pick, true_line(pick, series), series)
            if broken and not is_true(broken, series):
                made += 1
                caught += bool(problems(text_of(broken), nothing))
        results[name] = 100 * caught / tries
    alarms = sum(bool(problems(text_of(true_line(pick, series)), nothing)) for _ in range(tries))
    return results, 100 * alarms / tries


def grade_hard(evidence, sentences):
    """Returns the false sentences it missed and the true ones it wrongly flagged."""
    missed = [s for s in sentences["false"] if not problems(s, evidence)]
    flagged = [s for s in sentences["true"] if problems(s, evidence)]
    return missed, flagged


assert set(LABELS) == set(NAMES)
