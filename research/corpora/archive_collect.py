#!/usr/bin/env python3
"""Stream archived public web text into a local, source-stratified research corpus.

No archive text is published by this command. A source registry is an editorial
classification, not proof that every page belongs to a particular discipline.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
MAX_RECORD = 16 * 1024 * 1024
STOP = frozenset("the a an and or of to in for on with by as is are was were be been being this that these those it its at from which who what where when how not no can could would should may might will have has had do does did we our you your they their them he she his her but if then than also such".split())


def wet_records(stream):
    """Yield complete UTF-8 conversion records, honoring byte Content-Length."""
    while True:
        line = stream.readline()
        if not line:
            return
        if not line.strip():
            continue
        if not line.startswith(b"WARC/"):
            raise ValueError("Expected WARC version")
        headers = {}
        while True:
            line = stream.readline()
            if not line:
                raise ValueError("Truncated WARC header")
            if not line.strip():
                break
            name, sep, value = line.partition(b":")
            if not sep:
                raise ValueError("Invalid WARC header")
            headers[name.decode("ascii").lower()] = value.strip().decode("utf-8")
        size = int(headers["content-length"])
        if not 0 <= size <= MAX_RECORD:
            raise ValueError("Unsupported WARC record size")
        body = stream.read(size)
        if len(body) != size:
            raise ValueError("Truncated WARC body")
        if headers.get("warc-type") == "conversion" and headers.get("warc-target-uri"):
            yield headers, body.decode("utf-8", errors="replace")


def classify(url, registry):
    """Use the most specific matching host and path; never classify by word frequency."""
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return None
    host = u.hostname.lower()
    matches = [r for r in registry if (host == r["host"] or host.endswith("." + r["host"]))
               and (u.path == r["path"].rstrip("/") or u.path.startswith(r["path"]))]
    return max(matches, key=lambda r: (len(r["host"]), len(r["path"])), default=None)


def terms(text):
    """Count one occurrence per document; preserve phrase adjacency within lines."""
    found = set()
    for line in text.lower().splitlines():
        words = re.findall(r"[a-z][a-z0-9]*", line)
        for i in range(len(words)):
            for n in range(1, min(3, len(words) - i) + 1):
                phrase = words[i:i+n]
                if any(len(w) < 3 or w in STOP for w in phrase):
                    break
                found.add(" ".join(phrase))
    return found


def collect(records, registry, quota):
    """Deduplicate exact normalized content and cap each registered source."""
    seen = set()
    counts = Counter()
    for headers, text in records:
        source = classify(headers["warc-target-uri"], registry)
        if source is None or headers.get("warc-identified-content-language") != "eng":
            continue
        normalized = " ".join(text.split())
        if len(normalized.split()) < 100:
            continue
        digest = hashlib.sha256(normalized.encode()).hexdigest()
        key = (source["host"], source["path"])
        if digest in seen or counts[key] >= quota:
            continue
        seen.add(digest)
        counts[key] += 1
        yield {"id": digest, "url": headers["warc-target-uri"],
               "date": headers.get("warc-date", ""), "warc_id": headers.get("warc-record-id", ""),
               "sector": source["sector"], "field": source["field"], "subfield": source["subfield"],
               "source": "/".join(key), "rights": source["rights"], "text": text}


def index_documents(documents):
    """Average site rates within subfields, then subfield rates within fields.

    Missing terms contribute zero in sampled sites. Terms need two independent
    documents and two fields; no title or primary-engine scores are mixed in.
    """
    sizes = Counter()
    counts = defaultdict(Counter)
    for doc in documents:
        key = (doc["sector"], doc["field"], doc["subfield"], doc["source"])
        sizes[key] += 1
        for term in terms(doc["text"]):
            counts[term][key] += 1
    structure = defaultdict(lambda: defaultdict(list))
    for key in sizes:
        structure[key[:2]][key[2]].append(key)
    for term, hits in sorted(counts.items()):
        fields = {}
        for field, subs in structure.items():
            if sum(hits[k] for sites in subs.values() for k in sites) < 2:
                continue
            rate = sum(sum(hits[k] / sizes[k] for k in sites) / len(sites)
                       for sites in subs.values()) / len(subs)
            fields[":".join(field)] = rate
        if len(fields) < 2:
            continue
        yield {"term": term, "field_rates": "|".join(f"{f}={r:.8f}" for f, r in sorted(fields.items())),
               "qualifying_domain_df_over_size": "|".join(
                   f"{'/'.join(k)}:{v}/{sizes[k]}" for k, v in sorted(hits.items()))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wet", nargs="+", help="Local WET/WET.GZ paths or explicit Common Crawl data URLs")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--registry", type=Path, default=HERE / "archive-sources.tsv")
    p.add_argument("--quota", type=int, default=100)
    args = p.parse_args()
    if args.quota < 1:
        p.error("quota must be positive")
    with args.registry.open(encoding="utf-8", newline="") as f:
        registry = list(csv.DictReader(f, delimiter="\t"))
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {"status": "incomplete", "inputs": args.wet, "quota": args.quota,
                "registry_sha256": hashlib.sha256(args.registry.read_bytes()).hexdigest(),
                "record_kind": "archived_web_text", "distribution": "local research only"}
    path = args.output / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def records():
        for name in args.wet:
            if name.startswith("https://"):
                if urlsplit(name).hostname != "data.commoncrawl.org":
                    raise ValueError("Only explicit Common Crawl data URLs supported")
                raw = urlopen(Request(name, headers={"User-Agent": "OtherwiseResearch/1.0"}), timeout=60)
            else:
                raw = open(name, "rb")
            with raw:
                with (gzip.GzipFile(fileobj=raw) if name.endswith(".gz") else io.BufferedReader(raw)) as stream:
                    yield from wet_records(stream)

    with (args.output / "documents.jsonl").open("w", encoding="utf-8") as f:
        count = 0
        for doc in collect(records(), registry, args.quota):
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
            count += 1
    with (args.output / "documents.jsonl").open(encoding="utf-8") as f, \
         (args.output / "terms.tsv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["term", "field_rates", "qualifying_domain_df_over_size"], delimiter="\t")
        writer.writeheader()
        writer.writerows(index_documents(json.loads(line) for line in f))
    manifest.update(status="complete", documents=count)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
