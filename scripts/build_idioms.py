#!/usr/bin/env python3
"""Build data/idioms/idioms.tsv: every English idiom in IdiomKB, scored against each mechanism bridge.

Sources: IdiomKB (github.com/lishuang-w/IdiomKB, data/en_idiom_meaning.json), found through the Idioms Research inventory
(github.com/maafiah/IdiomsResearch). Each idiom's "idiom: meaning" text and each bridge's "name: definition" (from
concepts.md) are embedded with sentence-transformers/all-MiniLM-L6-v2; an idiom is tagged with its three nearest bridges
with each cosine. Nothing is dropped: low scores mark idioms that fit no mechanism well.
Setup: pip install sentence-transformers
Inputs: IdiomKB at commit 6743ae9e96a3b323960e747e41aaf22902c792fa (its idiom set matches the committed file);
        MAGPIE at 7fa677b82b9a772dfa54bbdd0fb414412d73db3b (pinned for future rebuilds; the commit first used was not recorded).
        Optional second file: MAGPIE_unfiltered.jsonl (github.com/hslh/magpie-corpus, CC BY 4.0). Its idioms that annotators
        judged idiomatic in at least one sentence are added when IdiomKB does not already have them. MAGPIE has no meanings,
        so those idioms are matched on the expression alone and their meaning column is empty.
Run:   python3 -I scripts/build_idioms.py /path/to/en_idiom_meaning.json [/path/to/MAGPIE_unfiltered.jsonl] > data/idioms/idioms.tsv
"""
import json, re, sys
from pathlib import Path
from sentence_transformers import SentenceTransformer

ref = Path(__file__).resolve().parent.parent / "data"
defs = dict(re.findall(r"^- `(\w+)`: (.*)$", (ref / "core" / "concepts.md").read_text(encoding="utf-8").split("## Problem tension")[0], re.M))
names = list(defs)
model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41")
bridge_vecs = model.encode([f"{n.replace('_', ' ')}: {d}" for n, d in defs.items()], normalize_embeddings=True)

# Two IdiomKB entries arrive with a broken apostrophe.
REPAIRS = {"camel\ufffds": "camel's", "one\u00e2\u20ac\u2122s": "one's"}


def repaired(text):
    for bad, good in REPAIRS.items():
        text = text.replace(bad, good)
    return text


rows = [{**e, "idiom": repaired(e["idiom"])} for e in json.load(open(sys.argv[1], encoding="utf-8")) if "\t" not in e["idiom"] + e["en_meaning"]]
if len(sys.argv) > 2:
    have = {e["idiom"].strip().lower() for e in rows}
    for line in open(sys.argv[2], encoding="utf-8"):
        m = json.loads(line)
        idiom = m["idiom"].strip()
        if m["label"] == "i" and idiom.lower() not in have and "\t" not in idiom:
            have.add(idiom.lower())
            rows.append({"idiom": idiom, "en_meaning": ""})
vecs = model.encode([f"{e['idiom']}: {e['en_meaning']}" if e["en_meaning"] else e["idiom"] for e in rows], normalize_embeddings=True, batch_size=128)
sims = vecs @ bridge_vecs.T

print("# idiom<TAB>meaning<TAB>three nearest bridges as bridge:cosine. Idioms and meanings from IdiomKB (Wang et al., AAAI 2024); tags are embedding matches, noisy; see NOTICE.md.")
for e, s in zip(rows, sims):
    top = s.argsort()[::-1][:3]
    print(f"{e['idiom'].strip()}\t{e['en_meaning'].strip()}\t{'|'.join(f'{names[i]}:{s[i]:.3f}' for i in top)}")
