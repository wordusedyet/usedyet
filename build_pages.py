"""Builds a page for every past Wordle answer (usedyet.com/<word>/) and sitemap.xml.
Runs each morning on GitHub after update.mjs. Only reads answers.json."""
import json, os, datetime as dt, html

ROOT = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(ROOT, "answers.json")))

def num(iso):
    x = dt.date.fromisoformat(iso)
    return "%d/%d/%d" % (x.month, x.day, x.year)

def nice(iso, weekday=True):
    x = dt.date.fromisoformat(iso)
    s = x.strftime("%b ") + str(x.day) + x.strftime(", %Y")
    return (x.strftime("%A, ") + s) if weekday else s

# soonest any word has come back, in days
gaps = []
for ps in d.values():
    ds = sorted(p[1] for p in ps)
    gaps += [(dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days for a, b in zip(ds, ds[1:])]
soonest = "{:,}".format(min(gaps)) if gaps else None

# short definitions (WordNet 3.0, Princeton University), made by make_definitions.py
dpath = os.path.join(ROOT, "definitions.json")
defs = json.load(open(dpath)) if os.path.exists(dpath) else {}

# which word was the answer on each puzzle number
by_num = {n: w for w, ps in d.items() for n, iso in ps}

def esc(s): return html.escape(s, quote=True)

def one_off(word):
    return sorted(w for w in d if w != word and sum(a != b for a, b in zip(w, word)) == 1)

def link(w):
    rep = "<sup>\u00d7%d</sup>" % len(d[w]) if len(d[w]) > 1 else ""
    return '<a class="pick" href="/%s/">%s%s</a>' % (w.lower(), w, rep)

def meaning_of(WORD):
    entry = defs.get(WORD)
    if entry and entry.get("defs"):
        lead = ('<p class="note">%s is a form of <b>%s</b>.</p>' % (WORD, entry["base"])) if entry.get("base") else ""
        items = "".join('<li><i>%s</i> %s</li>' % (esc(pos), esc(txt)) for pos, txt in entry["defs"])
        meaning = ('\n  <h2>What does %s mean?</h2>\n  %s<ul class="defs">%s</ul>\n  <p class="credit">Definitions from <a href="https://wordnet.princeton.edu/" target="_blank" rel="noopener">WordNet 3.0</a></p>' % (WORD, lead, items))
        meaning_txt = "; ".join(txt for pos, txt in entry["defs"])
    else:
        meaning, meaning_txt = "", ""
    return meaning, meaning_txt

# familiar words that have never been an answer get their own page too (list made by hand-checked script)
upath = os.path.join(ROOT, "unused_pages.txt")
unused = [w.strip().upper() for w in open(upath)] if os.path.exists(upath) else []
unused = [w for w in unused if len(w) == 5 and w not in d]

def build_unused(WORD):
    near = one_off(WORD)
    title = "Has %s been a Wordle answer? No, not yet | UsedYet" % WORD
    desc = "No, %s has never been a Wordle answer. See what %s means, past answers one letter off, and check any other word." % (WORD, WORD)
    meaning, meaning_txt = meaning_of(WORD)
    qa = [{"@type": "Question", "name": "Has %s been a Wordle answer?" % WORD,
           "acceptedAnswer": {"@type": "Answer", "text": "No. %s has never been a Wordle answer." % WORD}}]
    if meaning_txt:
        qa.append({"@type": "Question", "name": "What does %s mean?" % WORD,
                   "acceptedAnswer": {"@type": "Answer", "text": meaning_txt}})
    answer_html = f'''  <div class="answer go">
    <div class="big"><span class="dot"></span>Not used</div>
    <p><b>{WORD}</b> has never been a Wordle answer</p>
  </div>'''
    body_html = f'''
  <h2>Could {WORD} be a Wordle answer?</h2>
  <p class="note">It could be. Wordle accepts {WORD} as a guess, and it hasn't been the answer yet.</p>
'''
    return page_html(WORD, title, desc, qa, answer_html, meaning, body_html, near)

def build(WORD):
    used = WORD in d
    plays = sorted(d[WORD], key=lambda p: p[1]) if used else []
    if not used:
        return build_unused(WORD)
    when = " and ".join("%s (#%d)" % (nice(iso), n) for n, iso in plays)
    when_num = " and ".join("%s (#%d)" % (num(iso), n) for n, iso in plays)
    plays_attr = ",".join("%s|%d" % (iso, n) for n, iso in plays)
    last_iso = plays[-1][1]
    times = "twice" if len(plays) == 2 else ("%d times" % len(plays) if len(plays) > 2 else "")
    yes = "Already used, " + times if times else "Already used"
    near = one_off(WORD)
    if times:
        title = "Has %s been a Wordle answer? Yes, %s (latest %s, #%d) | UsedYet" % (WORD, times, nice(last_iso, False), plays[-1][0])
    else:
        title = "Has %s been a Wordle answer? Yes, %s (#%d) | UsedYet" % (WORD, nice(plays[0][1], False), plays[0][0])
    desc = "Yes, %s was the Wordle answer on %s. See what %s means, how long ago it was used, and check any other word." % (WORD, when, WORD)
    meaning, meaning_txt = meaning_of(WORD)
    # when it was used, with links to the answers either side (words not shown)
    facts = []
    for n, iso in plays:
        prev_w, next_w = by_num.get(n - 1), by_num.get(n + 1)
        nav = []
        if prev_w: nav.append('<a class="prev" href="/%s/">\u2190 Previous day\'s answer</a>' % prev_w.lower())
        if next_w: nav.append('<a class="next" href="/%s/">Next day\'s answer \u2192</a>' % next_w.lower())
        f = '<p class="note">Puzzle #%d on %s.</p>' % (n, nice(iso))
        if nav: f += '<p class="daynav">%s</p>' % "".join(nav)
        facts.append(f)
    facts_html = "".join(facts)
    # what Google reads: a question and its answer
    qa = [{"@type": "Question", "name": "Has %s been a Wordle answer?" % WORD,
           "acceptedAnswer": {"@type": "Answer", "text": "Yes. %s was the Wordle answer on %s." % (WORD, when)}}]
    if meaning_txt:
        qa.append({"@type": "Question", "name": "What does %s mean?" % WORD,
                   "acceptedAnswer": {"@type": "Answer", "text": meaning_txt}})
    answer_html = f'''  <div class="answer">
    <div class="big"><span class="dot"></span>{yes}</div>
    <p id="used" data-word="{WORD}" data-plays="{plays_attr}" data-last="{last_iso}" data-soon="{soonest}"><b>{WORD}</b> was the Wordle answer on {when_num}</p>
  </div>'''
    body_html = f'''
  <h2>Could {WORD} be the answer again?</h2>
  <p class="note">It's possible but unlikely. Since February 2026 the New York Times has occasionally brought back old answers. <span id="since" data-word="{WORD}" data-soon="{soonest}">The soonest any word has returned is {soonest} days.</span></p>

  <h2>{WORD} in Wordle</h2>
  <div class="facts">{facts_html}</div>
'''
    return page_html(WORD, title, desc, qa, answer_html, meaning, body_html, near)

def page_html(WORD, title, desc, qa, answer_html, meaning, body_html, near):
    ld = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": qa}, ensure_ascii=False).replace("</", "<\\/")
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#14132a">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="https://usedyet.com/{WORD.lower()}/">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="UsedYet">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:image" content="https://usedyet.com/og-image.png?v=5">
<meta property="og:url" content="https://usedyet.com/{WORD.lower()}/">
<script type="application/ld+json">{ld}</script>
<style>
  :root {{ color-scheme: dark;
    --bg: light-dark(#f6f4ef,#14132a); --ink: light-dark(#1d1b3a,#f2f0ff); --muted: light-dark(#6b6880,#a29fbd);
    --card: light-dark(#ffffff,#1f1d3d); --line: light-dark(#e3dfd6,#34315a);
    --go: light-dark(#0f8a5f,#3fd39a); --go-bg: light-dark(#e3f5ec,#12392c);
    --stop: light-dark(#c8323c,#ff6b74); --stop-bg: light-dark(#fbe6e7,#3d1a22); }}
  :root, :root[data-theme=light], :root[data-theme=dark] {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; }}
  html {{ scrollbar-gutter: stable; }}
  /* opened from the home screen: keep the logo clear of the status bar */
  @media (display-mode: standalone) {{ html body {{ padding-top: calc(env(safe-area-inset-top) + 44px); }} }}
  body {{ font-family: ui-rounded, "SF Pro Rounded", system-ui, -apple-system, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--ink); display: flex; flex-direction: column; align-items: center;
    padding: max(12px, env(safe-area-inset-top)) 20px 24px; min-height: 100dvh; }}
  main {{ width: 100%; max-width: 440px; flex: 1; }}
  .top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; }}
  .logo {{ font-size: 30px; font-weight: 700; color: var(--ink); text-decoration: none; letter-spacing: -0.02em; }}
  .logo span {{ color: var(--go); }}
  .top a.check {{ font-size: 13px; font-weight: 700; color: light-dark(#ffffff,#0b1f17); background: var(--go); text-decoration: none; padding: 6px 12px; border-radius: 999px; white-space: nowrap; }}
  .top a.check:focus-visible, .cta:focus-visible {{ outline: 2px solid var(--ink); outline-offset: 2px; }}
  h1 {{ font-size: 24px; line-height: 1.15; letter-spacing: -0.02em; margin: 0 0 20px; }}
  .answer + h2 {{ margin-top: 20px; }}
  .answer {{ background: var(--stop-bg); border: 2px solid var(--stop); border-radius: 14px; padding: 14px 16px; text-align: center; }}
  .answer .big {{ font-size: clamp(15px, 4.4vw, 19px); font-weight: 800; color: var(--stop); display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 6px; }}
  .answer .dot {{ width: 14px; height: 14px; border-radius: 50%; background: var(--stop); flex: none; }}
  .answer.go {{ background: var(--go-bg); border-color: var(--go); }}
  .answer.go .big {{ color: var(--go); }}
  .answer.go .dot {{ background: var(--go); }}
  .answer p {{ margin: 6px 0 0; font-size: 15px; line-height: 1.45; color: var(--muted); }}
  #used {{ font-size: 13px; }}
  .answer .reuse {{ display: block; margin-top: 6px; font-size: 11.5px; font-style: italic; opacity: .9; }}
  .answer p b {{ color: inherit; font-weight: inherit; }}
  .cta {{ display: block; text-align: center; margin: 22px 0 4px; padding: 13px 16px; border-radius: 999px;
    background: var(--go); color: light-dark(#ffffff,#0b1f17); font-weight: 700; font-size: 16px; text-decoration: none; }}
  h2 {{ font-size: 17px; margin: 26px 0 6px; }}
  .note + h2, .credit + h2, .facts + h2 {{ margin-top: 16px; }}
  .defs {{ margin: 0 0 6px; padding-left: 20px; font-size: 14px; line-height: 1.45; color: var(--muted); }}
  .defs li {{ margin: 0 0 4px; }}
  .defs i {{ color: var(--ink); font-style: italic; margin-right: 2px; }}
  .note b {{ color: var(--ink); }}
  .daynav {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: 2px 0 10px; font-size: 14px; color: var(--muted); }}
  .daynav a {{ color: var(--muted); font-weight: 400; text-underline-offset: 3px; }}
  .daynav a:hover {{ color: var(--ink); }}
  .daynav .prev + .next::before {{ content: "\u00b7"; margin-right: 10px; color: var(--muted); display: inline-block; }}
  .credit {{ font-size: 12px; color: var(--muted); margin: 0 0 6px; }}
  .credit a {{ color: var(--muted); text-underline-offset: 2px; }}
  .note {{ font-size: 14px; color: var(--muted); margin: 0 0 6px; line-height: 1.45; }}
  .grp {{ display: flex; flex-wrap: wrap; margin: 0; font-size: 15px; line-height: 2; }}
  .pick {{ color: var(--ink); text-decoration: none; padding: 0 9px; border-right: 1px solid var(--line); letter-spacing: 0.04em; }}
  .pick:hover {{ color: var(--go); text-decoration: underline; }}
  .pick sup {{ font-size: 10px; color: var(--stop); margin-left: 2px; }}
  .share {{ margin: 20px 0 0; }}
  .share button {{
    font: inherit; font-size: 15px; color: var(--ink); background: var(--card);
    border: 2px solid var(--line); border-radius: 999px; padding: 10px 18px; min-height: 44px; cursor: pointer;
  }}
  .share button span {{ color: var(--go); font-weight: 700; }}
  .share button:hover {{ border-color: var(--go); }}
  .share button:focus-visible {{ outline: 2px solid var(--ink); outline-offset: 2px; }}
  #shareMsg {{ display: block; font-size: 13px; color: var(--muted); min-height: 18px; margin-top: 6px; padding-bottom: env(safe-area-inset-bottom); }}
  .motto {{ font-size: 15px; font-weight: 400; color: var(--ink); margin: 0 0 10px; }}
  .legal {{ margin: 14px 0 0; }}
  .tip {{ font-size: 15px; color: var(--ink); line-height: 1.5; margin: 0 0 12px; }}
  .tip a {{ color: var(--go); font-weight: 400; text-underline-offset: 3px; white-space: nowrap; }}
  .tip a:focus-visible {{ outline: 2px solid var(--ink); outline-offset: 2px; border-radius: 4px; }}
  footer {{ width: 100%; max-width: 440px; font-size: 12px; color: var(--muted); line-height: 1.5; margin-top: 28px; text-align: center; }}
</style>
</head>
<body>
<main>
  <div class="top">
    <a class="logo" href="/">Used<span>Yet</span>?</a>
    <a class="check" href="/">Check another word</a>
  </div>

  <h1>Has {WORD} been a Wordle answer?</h1>
{answer_html}
{meaning}
{body_html}

  <h2>Past answers one letter off</h2>
  <p class="note">{"These past answers differ from " + WORD + " by a single letter." if near else "No past answers are one letter off from " + WORD + "."}</p>
  <p class="grp">{"".join(link(w) for w in near)}</p>
  <a class="cta bottom" href="/">Check another word</a>
</main>
<footer>
  <p class="motto">Time-saving. Spoiler-free.</p>
  <p class="tip">If UsedYet saved your streak, please <a href="https://ko-fi.com/wordusedyet" target="_blank" rel="noopener">toss a coin in the jar</a>. THANK(S)!</p>
  <p class="share"><button id="shareBtn" type="button">Know a Wordle player? <span>Share UsedYet</span></button><span id="shareMsg" role="status" aria-live="polite"></span></p>
  <p class="legal">Not affiliated with the NYT, owner of Wordle.</p>
</footer>
<script>
{{
  const el = document.getElementById("used");
  if (el) {{
  const now = new Date();
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const daysSince = (iso) => {{ const [y, m, d] = iso.split("-").map(Number); return Math.round((today - Date.UTC(y, m - 1, d)) / 86400000); }};
  const agoOf = (n) => n <= 0 ? "today" : n === 1 ? "yesterday" : n.toLocaleString("en-US") + " days ago";
  const num = (iso) => {{ const [y, m, d] = iso.split("-").map(Number); return m + "/" + d + "/" + y; }};
  const plays = el.dataset.plays.split(",").map((s) => s.split("|")).sort((a, b) => (a[0] < b[0] ? 1 : -1));
  const days = daysSince(el.dataset.last);
  const lines = plays.length > 1
    ? plays.slice().reverse().map(([iso, n], i) => (i ? "Used again " : "Used ") + agoOf(daysSince(iso)) + " (#" + n + ")")
    : ["Last used " + agoOf(daysSince(plays[0][0])) + " (#" + plays[0][1] + ")"];
  const parts = [];
  lines.forEach((l, i) => {{ if (i) parts.push(document.createElement("br")); parts.push(l); }});
  if (el.dataset.soon) {{
    const r = document.createElement("span"); r.className = "reuse";
    r.append("Wordle now reuses old answers.", document.createElement("br"), "Fastest comeback so far: " + Number(el.dataset.soon).toLocaleString("en-US") + " days");
    parts.push(r);
  }}
  el.replaceChildren(...parts);
  const since = document.getElementById("since");
  if (since && days > 0) since.textContent = "It's been " + days.toLocaleString("en-US") + (days === 1 ? " day" : " days") + " since " + since.dataset.word + " was last used, and the soonest any word has returned is " + since.dataset.soon + " days.";
  }}
}}
// Share button: phone share menu where available, otherwise copy the link.
{{
  const url = "https://usedyet.com/";
  const text = "Check if your Wordle guess has been used before:";
  const msg = document.getElementById("shareMsg");
  const say = (s) => {{ msg.textContent = s; clearTimeout(say.t); say.t = setTimeout(() => (msg.textContent = ""), 4000); }};
  document.getElementById("shareBtn").addEventListener("click", async () => {{
    if (navigator.share) {{
      try {{ await navigator.share({{ title: "UsedYet", text, url }}); return; }}
      catch (e) {{ if (e && e.name === "AbortError") return; }}
    }}
    try {{ await navigator.clipboard.writeText(url); say("Link copied! Paste it anywhere."); }}
    catch {{ say("Copy this link: usedyet.com"); }}
  }});
}}
</script>
<!-- Cloudflare Web Analytics --><script defer src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{{"token": "84f06d92c07e434ea5df443ca442bb3c"}}'></script><!-- End Cloudflare Web Analytics -->
</body>
</html>
"""
    folder = os.path.join(ROOT, WORD.lower())
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "index.html")
    old = open(path).read() if os.path.exists(path) else None
    if old != page:
        open(path, "w").write(page)
        return 1
    return 0

import re
smap = os.path.join(ROOT, "sitemap.xml")
old_mod = dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", open(smap).read())) if os.path.exists(smap) else {}
today = dt.date.today().isoformat()
mods = {}
changed = 0
pages = sorted(set(d) | set(unused))
for w in pages:
    u = "https://usedyet.com/%s/" % w.lower()
    if build(w):
        changed += 1; mods[u] = today
    else:
        mods[u] = old_mod.get(u, today)
mods["https://usedyet.com/"] = today

urls = ["https://usedyet.com/"] + ["https://usedyet.com/%s/" % w.lower() for w in pages]
sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
sitemap += "".join("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (u, mods[u]) for u in urls)
sitemap += "</urlset>\n"
open(os.path.join(ROOT, "sitemap.xml"), "w").write(sitemap)
print("word pages: %d total (%d never used), %d written; sitemap: %d urls; soonest repeat: %s days" % (len(pages), len(unused), changed, len(urls), soonest))
