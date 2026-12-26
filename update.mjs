// Adds any missing past Wordle answers to answers.json.
// Runs once a day on GitHub. It only ever adds answers up to YESTERDAY
// (New York time), so the site never reveals today's puzzle.

import { readFileSync, writeFileSync } from "node:fs";

const FILE = new URL("./answers.json", import.meta.url);
const LAUNCH = "2021-06-19"; // puzzle #0
const MAX_DAYS_PER_RUN = 60;

const DAY = 86400000;
const toDate = (iso) => new Date(iso + "T00:00:00Z");
const toIso = (d) => d.toISOString().slice(0, 10);
const addDays = (iso, n) => toIso(new Date(toDate(iso).getTime() + n * DAY));
const puzzleNumber = (iso) => Math.round((toDate(iso) - toDate(LAUNCH)) / DAY);

function yesterdayInNewYork() {
  const today = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit",
  }).format(new Date());
  return addDays(today, -1);
}

async function fetchAnswer(iso) {
  const res = await fetch(`https://www.nytimes.com/svc/wordle/v2/${iso}.json`, {
    headers: { "User-Agent": "Mozilla/5.0 (compatible; UsedYet daily update)" },
  });
  if (!res.ok) throw new Error(`NYT returned HTTP ${res.status} for ${iso}`);
  const data = await res.json();
  const word = String(data.solution || "").toUpperCase();
  if (!/^[A-Z]{5}$/.test(word)) throw new Error(`Unexpected answer for ${iso}: ${JSON.stringify(data.solution)}`);
  if (data.print_date && data.print_date !== iso) throw new Error(`Asked for ${iso} but got ${data.print_date}`);
  return word;
}

const answers = JSON.parse(readFileSync(FILE, "utf8"));
const latest = Object.values(answers).flat().map((p) => p[1]).sort().at(-1);
const end = yesterdayInNewYork();

let added = 0;
for (let iso = addDays(latest, 1), i = 0; iso <= end && i < MAX_DAYS_PER_RUN; iso = addDays(iso, 1), i++) {
  const word = await fetchAnswer(iso);
  const plays = (answers[word] ||= []);
  if (!plays.some((p) => p[1] === iso)) {
    plays.push([puzzleNumber(iso), iso]);
    plays.sort((a, b) => a[1].localeCompare(b[1]));
    added++;
    console.log(`Added ${iso} (#${puzzleNumber(iso)})${plays.length > 1 ? " - a repeat" : ""}`);
  }
}

if (added) {
  const sorted = Object.fromEntries(Object.keys(answers).sort().map((k) => [k, answers[k]]));
  writeFileSync(FILE, JSON.stringify(sorted));
}
console.log(added ? `Done: ${added} new answer(s).` : `Already up to date through ${latest}.`);
