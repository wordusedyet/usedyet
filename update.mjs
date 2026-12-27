// Adds any missing past Wordle answers to answers.json.
// Runs once a day on GitHub. It only ever adds answers up to YESTERDAY
// (New York time), so the site never reveals today's puzzle.

import { readFileSync, writeFileSync } from "node:fs";

const FILE = new URL("./answers.json", import.meta.url);
const PAGE = new URL("./index.html", import.meta.url);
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

// Write the lists and numbers straight into index.html, so search engines
// can read them without running the page's script. The script rebuilds the
// same content from answers.json when the page loads.
renderPage(answers);

function renderPage(d) {
  const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const DAYS = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
  const parts = (iso) => iso.split("-").map(Number);
  const fmt = (iso) => { const [y, m, dd] = parts(iso); return `${MONTHS[m - 1]} ${dd}, ${y}`; };
  const longDate = (iso) => { const [y, m, dd] = parts(iso); return `${DAYS[new Date(Date.UTC(y, m - 1, dd)).getUTCDay()]}, ${MONTHS[m - 1]} ${dd}`; };

  const plays = [];
  for (const [w, ps] of Object.entries(d)) for (const [n, iso] of ps) plays.push({ w, n, iso });
  plays.sort((a, b) => b.iso.localeCompare(a.iso));
  const words = Object.keys(d).sort();

  const fill = {
    through: fmt(plays[0].iso),
    recent: plays.slice(0, 10).map((p) =>
      `<li><b>${longDate(p.iso)} (#${p.n}):</b> <button class="pick" data-w="${p.w}">${p.w}</button></li>`).join(""),
    allLabel: `All past answers (${words.length.toLocaleString("en-US")})`,
    all: words.map((w) =>
      `<button class="pick" data-w="${w}">${w}${d[w].length > 1 ? `<sup>×${d[w].length}</sup>` : ""}</button>`).join(""),
    count: words.length.toLocaleString("en-US"),
    repeats: String(words.filter((w) => d[w].length > 1).length),
    ...(() => { const q = quickest(d); return q ? { quickWord: q.word, quickGap: q.gap, quickRange: q.range } : {}; })(),
    latestNum: `#${plays[0].n}`,
  };

  let html = readFileSync(PAGE, "utf8");
  for (const [id, inner] of Object.entries(fill)) {
    const re = new RegExp(`(<(\\w+)\\b[^>]*\\bid="${id}"[^>]*>)[\\s\\S]*?(</\\2>)`);
    if (!re.test(html)) throw new Error(`index.html is missing the element with id="${id}"`);
    html = html.replace(re, (_, open, _tag, close) => open + inner + close);
  }
  writeFileSync(PAGE, html);
}

function quickest(d) {
  const M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  let best = null;
  for (const [w, ps] of Object.entries(d)) {
    if (ps.length < 2) continue;
    const ds = ps.map((p) => p[1]).sort();
    for (let i = 1; i < ds.length; i++) {
      const days = Math.round((Date.parse(ds[i]) - Date.parse(ds[i - 1])) / 86400000);
      if (!best || days < best.days) best = { w, a: ds[i - 1], b: ds[i], days };
    }
  }
  if (!best) return null;
  const [ay, am, ad] = best.a.split("-").map(Number), [by, bm, bd] = best.b.split("-").map(Number);
  let months = (by - ay) * 12 + (bm - am) - (bd < ad ? 1 : 0);
  const gap = best.days < 60 ? best.days + " days" : months < 24 ? months + " months" : (Math.round(months / 1.2) / 10) + " years";
  return { word: best.w, gap, range: "(" + M[am - 1] + " " + ay + " \u2192 " + M[bm - 1] + " " + by + ")" };
}
