"""One-time helper: writes definitions.json (short WordNet 3.0 definitions for every
5-letter word in words.txt). Not run by the daily update. Needs: pip install nltk,
then nltk.download('wordnet'). WordNet 3.0 Copyright 2006 by Princeton University."""
import json, os
from nltk.corpus import wordnet as wn

ROOT = os.path.dirname(os.path.abspath(__file__))
POS = {"n": "noun", "v": "verb", "a": "adjective", "s": "adjective", "r": "adverb"}

def tidy(t):
    t = t.strip()
    if len(t) > 140 and ";" in t:
        t = t.split(";")[0].strip()
    return t[0].upper() + t[1:] if t else t

out = {}
words = [w.strip().upper() for w in open(os.path.join(ROOT, "words.txt")) if len(w.strip()) == 5]
for W in words:
    w = W.lower()
    ss = wn.synsets(w)
    if not ss:
        continue
    exact = [s for s in ss if w in [l.name().lower() for l in s.lemmas()]]
    entry = {}
    if not exact:
        base = None
        for p in ("v", "n", "a", "r"):
            m = wn.morphy(w, p)
            if m and m != w:
                base = m; break
        if not base:
            continue
        entry["base"] = base.upper()
        use = ss
    else:
        use = exact
    seen, defs = set(), []
    for s in use:
        t = tidy(s.definition())
        if t.lower() in seen:
            continue
        seen.add(t.lower()); defs.append([POS.get(s.pos(), ""), t])
        if len(defs) == 2:
            break
    entry["defs"] = defs
    out[W] = entry
json.dump(out, open(os.path.join(ROOT, "definitions.json"), "w"), separators=(",", ":"), sort_keys=True)
print("definitions for", len(out), "of", len(words), "words")
