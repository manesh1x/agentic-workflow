import { readFileSync } from "node:fs";
import { review } from "../docs/check.js";

const { evidence, cases } = JSON.parse(readFileSync(process.argv[2], "utf8"));
let bad = 0;
for (const { text, claims } of cases) {
  const mine = JSON.stringify(review(text, evidence).map(({ line, quote, ok, note }) => ({ line, quote, ok, note })));
  if (mine !== JSON.stringify(claims) && bad++ < 3) console.log(`${text}\n  python ${JSON.stringify(claims)}\n  page   ${mine}`);
}
console.log(`${cases.length - bad} of ${cases.length} agree`);
process.exit(bad ? 1 : 0);
