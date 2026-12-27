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
    ...azLists(d),
    count: words.length.toLocaleString("en-US"),
    repeats: String(words.filter((w) => d[w].length > 1).length),
    ...facts(d),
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

function facts(d) {
  const words = Object.keys(d);
  const out = {};
  const q = quickest(d);
  if (q) Object.assign(out, { quickWord: q.word, quickGap: q.gap, quickRange: q.range });
  const starters = ["CRANE", "SLATE", "AUDIO", "STARE", "RAISE", "ARISE", "CRATE", "TRACE", "ADIEU"];
  const once = starters.filter((w) => d[w] && d[w].length === 1);
  const more = starters.filter((w) => d[w] && d[w].length > 1);
  const never = starters.filter((w) => !d[w]);
  const join = (a) => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  let s = "";
  if (once.length) s += join(once) + (once.length > 1 ? " have all been answers" : " has been an answer");
  if (more.length) s += (s ? ", and " : "") + join(more) + " " + (more.length > 1 ? "have" : "has") + " been one twice";
  s += ".";
  if (never.length) s += " " + join(never) + " " + (never.length > 1 ? "have" : "has") + " never been the answer.";
  out.starters = s;
  const count = (f) => words.filter(f).length;
  const first = {}; for (const w of words) first[w[0]] = (first[w[0]] || 0) + 1;
  const firstSorted = Object.entries(first).sort((a, b) => b[1] - a[1]);
  out.firstLetter = firstSorted[0][0];
  out.firstCount = String(firstSorted[0][1]);
  out.firstShare = "about 1 in " + Math.round(words.length / firstSorted[0][1]);
  out.firstNext = join(firstSorted.slice(1, 5).map((x) => x[0]));
  const dbl = count((w) => new Set(w).size < 5);
  out.doublePct = Math.round(100 * dbl / words.length) + "%";
  const letters = {}; for (const w of words) for (const ch of new Set(w)) letters[ch] = (letters[ch] || 0) + 1;
  const lSorted = Object.entries(letters).sort((a, b) => b[1] - a[1]);
  out.topLetter = lSorted[0][0];
  out.topLetterCount = lSorted[0][1].toLocaleString("en-US");
  out.topLetterNext = join(lSorted.slice(1, 6).map((x) => x[0]));
  out.pluralCount = String(count((w) => w.endsWith("S") && !w.endsWith("SS")));
  Object.assign(out, lastRepeat(d));
  return out;
}

function azLists(d) {
  const words = Object.keys(d).sort();
  const groups = {};
  for (const w of words) (groups[w[0]] ||= []).push(w);
  const pick = (w) => '<button class="pick" data-w="' + w + '">' + w + (d[w].length > 1 ? "<sup>\u00d7" + d[w].length + "</sup>" : "") + "</button>";
  const az = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").map((l) => groups[l]
    ? '<button class="jump" data-l="' + l + '">' + l + "</button>"
    : '<span class="jump off">' + l + "</span>").join("");
  const all = Object.keys(groups).sort().map((l) =>
    '<h4 class="ltr" id="L-' + l + '">' + l + '</h4><p class="grp">' + groups[l].map(pick).join("") + "</p>").join("");
  return { az, all };
}

function lastRepeat(d) {
  const M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  let best = null;
  for (const [w, ps] of Object.entries(d)) {
    if (ps.length < 2) continue;
    const ds = ps.map((p) => p[1]).sort();
    const last = ds[ds.length - 1], prev = ds[ds.length - 2];
    if (!best || last > best.last) best = { w, last, prev };
  }
  if (!best) return {};
  const days = Math.round((Date.parse(best.last) - Date.parse(best.prev)) / 86400000);
  const [ly, lm, ld] = best.last.split("-").map(Number), [py, pm] = best.prev.split("-").map(Number);
  return {
    lastRepWord: best.w,
    lastRepDate: M[lm - 1] + " " + ld + ", " + ly,
    lastRepGap: days.toLocaleString("en-US") + " days after it first appeared (" + M[pm - 1] + " " + py + ")",
  };
}
