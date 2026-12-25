"""Checks a digest against the data the tools returned. No AI is involved.

Every number has to match a reading, a change between two readings, or the gap between the two
Treasury yields. It has to belong to the series the sentence names, and to the date it gives.
Every link has to be one a tool returned.

docs/check.js is the same thing in JavaScript for the web page, and a test keeps the two identical.
"""

import re
from dataclasses import dataclass

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
NAMES = {
    "cpi": (r"\bcpi\b|consumer prices?|inflation", "consumer prices"),
    "unemployment": (r"unemployment|jobless rate", "unemployment"),
    "consumer_spending": (r"consumer spending", "consumer spending"),
    "consumer_sentiment": (r"sentiment", "consumer sentiment"),
    "fed_funds_rate": (r"(?:fed|federal) funds", "the federal funds rate"),
    "treasury_2y": (r"\b(?:2|two)-year", "the 2-year yield"),
    "treasury_10y": (r"\b(?:10|ten)-year", "the 10-year yield"),
}
PERCENTS = {"unemployment", "fed_funds_rate", "treasury_2y", "treasury_10y"}  # already in percent

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
DATE = re.compile(
    r"\b(?:(\d{4})-(\d\d)-(\d\d)|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
    r"(?:\s+(\d{1,2})(?!\d))?(?:,?\s+(\d{4}))?)\b"
)
NUMBER = re.compile(r"\$?(\d[\d,]*(?:\.\d+)?)(?:\s?(%|percentage points?|basis points?|points?|trillion|billion))?")
SENTENCE = re.compile(r"(?<=[a-z0-9%)])\.\s+(?=[A-Z\[])")
UP = re.compile(r"\b(?:rose|up|higher|climbed|increased|gained)\b", re.I)
DOWN = re.compile(r"\b(?:fell|down|lower|dropped|decreased|eased|slipped)\b", re.I)
OWN_DATE = re.compile(r"\s*(?:in|on|for)\s+")  # "4.1% in October": the date right after a number belongs to it
ADVICE = re.compile(r"\b(?:buy|sell|go long|go short|overweight|underweight)\b(?!-)", re.I)


@dataclass
class Claim:
    line: int  # counting from 1
    quote: str
    ok: bool
    note: str  # where it came from, or what is wrong


@dataclass
class Match:
    date: str
    note: str
    change: float = 0  # nonzero if the number is a change
    start: str = ""  # and the date it is measured from


def show(date, monthly):
    month = MONTHS[int(date[5:7]) - 1].capitalize()
    return f"{month} {date[:4]}" if monthly else f"{month} {int(date[8:])}, {date[:4]}"


def is_monthly(rows):
    return all(date.endswith("-01") for date, _ in rows)


def dates_meant(text, rows):
    """The reading dates a sentence refers to. "November" alone means the most recent November."""
    found = set()
    for y, m, d, name, day, year in DATE.findall(text):
        month = int(m) if m else MONTHS.index(name.lower()) + 1
        year, day = int(y or year or 0), int(d or day or 0)
        hits = [
            date for date, _ in rows
            if int(date[5:7]) == month and (not year or int(date[:4]) == year) and (not day or is_monthly(rows) or int(date[8:]) == day)
        ]
        if hits:
            found.add(max(hits))
    return found


def close(value, number, places):
    return abs(value - number) <= 0.5 * 10**-places + 1e-9


def matches(name, rows, number, places, unit, starts):
    """Every way this number could have come from this series."""
    monthly, label, found = is_monthly(rows), NAMES[name][1], []
    for i, (date, value) in enumerate(rows):
        if name in PERCENTS:
            level = value if unit in ("", "%") else None
        elif name == "consumer_spending":
            level = value / 1000 if unit == "trillion" else value if unit in ("", "billion") else None
        else:
            level = value if unit in ("", "point") else None
        if level is not None and close(level, number, places):
            found.append(Match(date, f"{label}, {show(date, monthly)}"))

        for j in range(i):
            then, before = rows[j]
            if not (j == i - 1 or (monthly and j == i - 12) or then in starts):
                continue
            change = value - before
            if name in PERCENTS:
                size = abs(change) * 100 if unit == "basis point" else abs(change) if unit == "point" else None
            else:
                size = abs(change) / before * 100 if unit == "%" else abs(change) if unit == "point" else None
            if size is not None and close(size, number, places) and change:
                found.append(Match(date, f"{label}, {show(then, monthly)} to {show(date, monthly)}", change, then))
    return found


def gap_matches(series, number, places, unit):
    two = dict(series["treasury_2y"])
    found = []
    for date, ten in series["treasury_10y"]:
        if date in two and unit in ("point", "basis point", "%"):
            gap = abs(ten - two[date]) * (100 if unit == "basis point" else 1)
            if close(gap, number, places):
                found.append(Match(date, f"10-year minus 2-year, {show(date, False)}"))
    return found


def judge_number(series, named, dated, starts, number, places, unit):
    """Is this number real? Returns (ok, note, change).

    `dated` holds the reading dates it could be about. `starts` holds the dates a change could be
    measured from, when the sentence says "from" or "since".
    """
    if not named:
        return False, "This number isn't tied to any data the tools returned.", 0
    if not dated:
        return False, "The tools returned nothing for this date.", 0
    found = [m for name in named for m in matches(name, series[name], number, places, unit, starts)]
    if "treasury_2y" in named and "treasury_10y" in named:
        found += gap_matches(series, number, places, unit)
    latest = {series[name][-1][0] for name in named}
    for m in found:
        # "Up 3.7% since November 2025" gives only the starting date, so it has to mean up to now.
        if m.date in dated or (m.start in starts and m.date in latest):
            return True, m.note, m.change
    if found:
        return False, f"Old number: this is {found[-1].note}.", 0
    for name, rows in series.items():
        if name not in named and unit in ("", "%") and close(rows[-1][1], number, places) and places:
            return False, f"Wrong series: this is {NAMES[name][1]}, {show(rows[-1][0], is_monthly(rows))}.", 0
    return False, "No reading or change matches this number.", 0


def wrong_direction(sentence, series, named, meant, changes):
    ups, downs = UP.search(sentence), DOWN.search(sentence)
    if len(named) != 1 or bool(ups) == bool(downs):
        return None
    word, (name,) = (ups or downs).group(), named
    rows = series[name]
    if changes:
        change = changes[0]
    else:
        values, dates = dict(rows), [date for date, _ in rows]
        end = max(meant[name]) if meant[name] else dates[-1]
        others = sorted(meant[name] - {end})
        start = others[-1] if others else dates[max(0, dates.index(end) - 1)]
        change = values[end] - values[start]
    if (change > 0) == bool(ups) and change:
        return None
    truth = "rose" if change > 0 else "fell" if change < 0 else "did not change"
    return word, f"Wrong direction: {NAMES[name][1]} {truth}."


def review_links(line, titles):
    for words, link in LINK.findall(line):
        if link not in titles:
            yield words, False, "No tool returned this link."
        elif words.strip() not in titles[link]:
            yield words, False, "The words don't match the headline at this link."
        else:
            yield words, True, "headline from the feeds"


def review_sentence(sentence, series, named):
    meant = {name: dates_meant(sentence, series[name]) for name in named}
    mentioned = set().union(*meant.values())
    starts = mentioned if re.search(r"\b(?:from|since)\b", sentence) else set()

    def blank(found):  # so that every position stays the same
        return " " * len(found.group())

    plain = DATE.sub(blank, re.sub(r"\b(?:2|10|two|ten)-year", blank, sentence))
    sound, changes = True, []
    for found in NUMBER.finditer(plain):
        digits, unit = found.group(1).rstrip(","), (found.group(2) or "").replace("percentage ", "")
        unit = unit[:-1] if unit.endswith("points") else unit
        if not unit and re.fullmatch(r"(?:19|20)\d\d", digits):
            continue  # a year
        joined = OWN_DATE.match(sentence, found.end())
        own = DATE.match(sentence, joined.end()) if joined else None
        if own:
            dated = {day for name in named for day in dates_meant(own.group(), series[name])}
        elif DATE.search(sentence):
            dated = mentioned
        else:
            dated = {series[name][-1][0] for name in named}
        places = len(digits.split(".")[1]) if "." in digits else 0
        ok, note, change = judge_number(series, named, dated, starts, float(digits.replace(",", "")), places, unit)
        sound = sound and ok
        if change:
            changes.append(change)
        yield found.group().strip(), ok, note

    wrong = wrong_direction(sentence, series, named, meant, changes) if sound else None
    if wrong:
        yield wrong[0], False, wrong[1]
    advice = ADVICE.search(sentence)
    if advice:
        yield advice.group(), False, "This reads like advice. A digest reports facts."


def review(text, evidence):
    """Every claim in the digest that can be checked, in order."""
    series = evidence["series"]
    titles = {h["link"]: h["title"] for h in evidence["headlines"]}
    claims = []
    for number, line in enumerate(text.split("\n"), 1):
        if line.startswith("#"):
            continue
        claims += [Claim(number, *found) for found in review_links(line, titles)]
        named = []
        for sentence in SENTENCE.split(LINK.sub("", line)):
            # "It was 4.1% in October" is about whatever the sentence before it named.
            named = [name for name in series if re.search(NAMES[name][0], sentence, re.I)] or named
            claims += [Claim(number, *found) for found in review_sentence(sentence, series, named)]
    return claims


def problems(text, evidence):
    return [claim for claim in review(text, evidence) if not claim.ok]
