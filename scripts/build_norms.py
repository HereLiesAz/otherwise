#!/usr/bin/env python3
"""Build data/norms/norms.tsv: "word<TAB>zipf" for every word in data/core/lexicon.tsv.

Zipf = log10(occurrences per billion words), from the `wordfreq` package (pip install wordfreq==3.1.1, which reproduces the committed file byte for byte).
Higher means more common, which is the order --norms expects. Words wordfreq has never seen get 0.
Words: the lexicon's WordNet terms and VerbNet verbs, the SWOW cue words in swow-words.tsv, the bridge names, and
the strongest SWOW associates (top 12 by R123 strength) of each of those, so the list covers the vocabulary a rewrite reaches for.
It also covers every lowercase word in swow/edges.tsv and wordfreq's 30,000 most common English words.
Run: python3 -I scripts/build_norms.py > data/norms/norms.tsv
"""
import sys
from pathlib import Path
from wordfreq import top_n_list, zipf_frequency

lexicon = Path(__file__).resolve().parent.parent / "data" / "core" / "lexicon.tsv"
words = set()
for line in lexicon.read_text(encoding="utf-8").splitlines():
    if not line or line.startswith("#"):
        continue
    f = line.split("\t")
    for col in (2, 4):
        if col < len(f):
            words.update(w.strip().lower() for w in f[col].split("|") if w.strip())

ref = Path(__file__).resolve().parent.parent / "data"
seeds = {w for w in words}
for line in (ref / "core" / "swow-words.tsv").read_text(encoding="utf-8").splitlines():
    if line and not line.startswith("#"):
        seeds.add(line.split("\t")[1].strip().lower())
for line in lexicon.read_text(encoding="utf-8").splitlines():
    if line and not line.startswith("#"):
        seeds.add(line.split("\t")[0].replace("_", " ").lower())
        seeds.add(line.split("\t")[0].split("_")[0].lower())
best = {}
with (ref / "swow" / "edges.tsv").open(encoding="utf-8") as fh:
    next(fh)
    for line in fh:
        cue, resp, strength = line.split("\t")[:3]
        if cue in seeds:
            best.setdefault(cue, []).append((float(strength), resp))
for cue, items in best.items():
    words.update(r for _, r in sorted(items, reverse=True)[:12] if r[:1].islower())
words.update(seeds)
# Full coverage: every lowercase word in the bundled SWOW vocabulary plus wordfreq's 30,000 most common English words.
with (ref / "swow" / "edges.tsv").open(encoding="utf-8") as fh:  # the vocabulary is every cue and response in the edges
    next(fh)
    for line in fh:
        for w in line.split("\t", 2)[:2]:
            if w[:1].islower():
                words.add(w)
words.update(top_n_list("en", 30000))

print("# word<TAB>zipf. Zipf frequency from wordfreq (see NOTICE.md); not COCA or ELP. Higher = more common.")
for w in sorted(words):
    print(f"{w}\t{zipf_frequency(w, 'en'):.2f}")
