// digest/check.py in JavaScript, so the web page can check a digest as you type.
// tests/same_as_python.mjs makes sure the two always agree.

const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const NAMES = {
  cpi: [/\bcpi\b|consumer prices?|inflation/i, "consumer prices"],
  unemployment: [/unemployment|jobless rate/i, "unemployment"],
  consumer_spending: [/consumer spending/i, "consumer spending"],
  consumer_sentiment: [/sentiment/i, "consumer sentiment"],
  fed_funds_rate: [/(?:fed|federal) funds/i, "the federal funds rate"],
  treasury_2y: [/\b(?:2|two)-year/i, "the 2-year yield"],
  treasury_10y: [/\b(?:10|ten)-year/i, "the 10-year yield"],
};
const PERCENTS = new Set(["unemployment", "fed_funds_rate", "treasury_2y", "treasury_10y"]);

const LINK = /\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g;
const DATE_TEXT = String.raw`\b(?:(\d{4})-(\d\d)-(\d\d)|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?(?:\s+(\d{1,2})(?!\d))?(?:,?\s+(\d{4}))?)\b`;
const NUMBER = /\$?(\d[\d,]*(?:\.\d+)?)(?:\s?(%|percentage points?|basis points?|points?|trillion|billion))?/g;
const SENTENCE = /(?<=[a-z0-9%)])\.\s+(?=[A-Z\[])/;
const UP = /\b(?:rose|up|higher|climbed|increased|gained)\b/i;
const DOWN = /\b(?:fell|down|lower|dropped|decreased|eased|slipped)\b/i;
const OWN_DATE = /\s*(?:in|on|for)\s+/y;
const ADVICE = /\b(?:buy|sell|go long|go short|overweight|underweight)\b(?!-)/i;

const monthOf = (date) => Number(date.slice(5, 7)), yearOf = (date) => Number(date.slice(0, 4)), dayOf = (date) => Number(date.slice(8));
const isMonthly = (rows) => rows.every(([date]) => date.endsWith("-01"));
const union = (sets) => new Set(sets.flatMap((s) => [...s]));
const latestOf = (dates) => [...dates].sort().at(-1);
const close = (value, number, places) => Math.abs(value - number) <= 0.5 * 10 ** -places + 1e-9;

function show(date, monthly) {
  const name = MONTHS[monthOf(date) - 1], month = name[0].toUpperCase() + name.slice(1);
  return monthly ? `${month} ${yearOf(date)}` : `${month} ${dayOf(date)}, ${yearOf(date)}`;
}

function datesMeant(text, rows) {
  const found = new Set();
  for (const [, y, m, d, name, day, year] of text.matchAll(new RegExp(DATE_TEXT, "g"))) {
    const month = m ? Number(m) : MONTHS.indexOf(name.toLowerCase()) + 1, inYear = Number(y || year || 0), onDay = Number(d || day || 0);
    const hits = rows.map(([date]) => date).filter((date) =>
      monthOf(date) === month && (!inYear || yearOf(date) === inYear) && (!onDay || isMonthly(rows) || dayOf(date) === onDay));
    if (hits.length) found.add(latestOf(hits));
  }
  return found;
}

function matches(name, rows, number, places, unit, starts) {
  const monthly = isMonthly(rows), label = NAMES[name][1], found = [];
  rows.forEach(([date, value], i) => {
    let level = null;
    if (PERCENTS.has(name)) level = unit === "" || unit === "%" ? value : null;
    else if (name === "consumer_spending") level = unit === "trillion" ? value / 1000 : unit === "" || unit === "billion" ? value : null;
    else level = unit === "" || unit === "point" ? value : null;
    if (level !== null && close(level, number, places)) found.push({ date, note: `${label}, ${show(date, monthly)}`, change: 0, start: "" });

    for (let j = 0; j < i; j++) {
      const [then, before] = rows[j];
      if (!(j === i - 1 || (monthly && j === i - 12) || starts.has(then))) continue;
      const change = value - before;
      let size = null;
      if (PERCENTS.has(name)) size = unit === "basis point" ? Math.abs(change) * 100 : unit === "point" ? Math.abs(change) : null;
      else size = unit === "%" ? (Math.abs(change) / before) * 100 : unit === "point" ? Math.abs(change) : null;
      if (size !== null && close(size, number, places) && change)
        found.push({ date, note: `${label}, ${show(then, monthly)} to ${show(date, monthly)}`, change, start: then });
    }
  });
  return found;
}

function gapMatches(series, number, places, unit) {
  const two = new Map(series.treasury_2y), found = [];
  for (const [date, ten] of series.treasury_10y)
    if (two.has(date) && ["point", "basis point", "%"].includes(unit)) {
      const gap = Math.abs(ten - two.get(date)) * (unit === "basis point" ? 100 : 1);
      if (close(gap, number, places)) found.push({ date, note: `10-year minus 2-year, ${show(date, false)}`, change: 0, start: "" });
    }
  return found;
}

function judgeNumber(series, named, dated, starts, number, places, unit) {
  if (!named.length) return [false, "This number isn't tied to any data the tools returned.", 0];
  if (!dated.size) return [false, "The tools returned nothing for this date.", 0];
  const found = named.flatMap((name) => matches(name, series[name], number, places, unit, starts));
  if (named.includes("treasury_2y") && named.includes("treasury_10y")) found.push(...gapMatches(series, number, places, unit));
  const latest = new Set(named.map((name) => series[name].at(-1)[0]));
  for (const m of found) if (dated.has(m.date) || (starts.has(m.start) && latest.has(m.date))) return [true, m.note, m.change];
  if (found.length) return [false, `Old number: this is ${found.at(-1).note}.`, 0];
  for (const [name, rows] of Object.entries(series))
    if (!named.includes(name) && (unit === "" || unit === "%") && close(rows.at(-1)[1], number, places) && places)
      return [false, `Wrong series: this is ${NAMES[name][1]}, ${show(rows.at(-1)[0], isMonthly(rows))}.`, 0];
  return [false, "No reading or change matches this number.", 0];
}

function wrongDirection(sentence, series, named, meant, changes) {
  const up = sentence.match(UP), down = sentence.match(DOWN);
  if (named.length !== 1 || Boolean(up) === Boolean(down)) return null;
  const [name] = named, rows = series[name];
  let change;
  if (changes.length) change = changes[0];
  else {
    const values = new Map(rows), dates = rows.map(([date]) => date), end = meant[name].size ? latestOf(meant[name]) : dates.at(-1);
    const others = [...meant[name]].filter((date) => date !== end);
    const start = others.length ? latestOf(others) : dates[Math.max(0, dates.indexOf(end) - 1)];
    change = values.get(end) - values.get(start);
  }
  if (change > 0 === Boolean(up) && change) return null;
  return [(up || down)[0], `Wrong direction: ${NAMES[name][1]} ${change > 0 ? "rose" : change < 0 ? "fell" : "did not change"}.`];
}

function* reviewSentence(sentence, series, named) {
  const meant = Object.fromEntries(named.map((name) => [name, datesMeant(sentence, series[name])]));
  const mentioned = union(Object.values(meant)), starts = /\b(?:from|since)\b/.test(sentence) ? mentioned : new Set();
  const blank = (found) => " ".repeat(found.length);
  const plain = sentence.replace(/\b(?:2|10|two|ten)-year/g, blank).replace(new RegExp(DATE_TEXT, "g"), blank);
  let sound = true;
  const changes = [];
  for (const found of plain.matchAll(NUMBER)) {
    const digits = found[1].replace(/,+$/, "");
    let unit = (found[2] || "").replace("percentage ", "");
    if (unit.endsWith("points")) unit = unit.slice(0, -1);
    if (!unit && /^(?:19|20)\d\d$/.test(digits)) continue;
    OWN_DATE.lastIndex = found.index + found[0].length;
    const own = OWN_DATE.test(sentence) && sentence.slice(OWN_DATE.lastIndex).match(new RegExp("^" + DATE_TEXT));
    const dated = own ? union(named.map((name) => datesMeant(own[0], series[name])))
      : new RegExp(DATE_TEXT).test(sentence) ? mentioned
      : new Set(named.map((name) => series[name].at(-1)[0]));
    const places = digits.includes(".") ? digits.split(".")[1].length : 0;
    const [ok, note, change] = judgeNumber(series, named, dated, starts, Number(digits.replaceAll(",", "")), places, unit);
    sound &&= ok;
    if (change) changes.push(change);
    yield { quote: found[0].trim(), ok, note };
  }
  const wrong = sound && wrongDirection(sentence, series, named, meant, changes);
  if (wrong) yield { quote: wrong[0], ok: false, note: wrong[1] };
  const advice = sentence.match(ADVICE);
  if (advice) yield { quote: advice[0], ok: false, note: "This reads like advice. A digest reports facts." };
}

export function review(text, evidence) {
  const { series } = evidence, titles = new Map(evidence.headlines.map((h) => [h.link, h.title])), claims = [];
  text.split("\n").forEach((line, i) => {
    if (line.startsWith("#")) return;
    const add = (claim) => claims.push({ line: i + 1, ...claim });
    for (const [, words, link] of line.matchAll(LINK)) {
      if (!titles.has(link)) add({ quote: words, ok: false, note: "No tool returned this link." });
      else if (!titles.get(link).includes(words.trim())) add({ quote: words, ok: false, note: "The words don't match the headline at this link." });
      else add({ quote: words, ok: true, note: "headline from the feeds" });
    }
    let named = [];
    for (const sentence of line.replace(LINK, "").split(SENTENCE)) {
      const here = Object.keys(series).filter((name) => NAMES[name][0].test(sentence));
      named = here.length ? here : named;
      for (const claim of reviewSentence(sentence, series, named)) add(claim);
    }
  });
  return claims;
}
