import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import filter_terms as ft
import merge_derived as md

HERE = Path(__file__).resolve().parent


def make_run(derived, name, fields, documents=10):
    """fields: {field_key: {"nodes": {term: (df, rate)}, "edges": {(a, b): (df, rate, ppmi)}, "vectors": {term: ctx}}}"""
    d = Path(derived) / name
    entries = []
    for key, spec in fields.items():
        f = d / key
        f.mkdir(parents=True)
        (f / "nodes.tsv").write_text("term\tdocument_frequency\tbalanced_rate\n" + "".join(
            f"{t}\t{df}\t{r:.8f}\n" for t, (df, r) in sorted(spec["nodes"].items())), encoding="utf-8")
        (f / "edges.tsv").write_text("left\tright\tdocument_frequency\tbalanced_rate\tcontext_ppmi\n" + "".join(
            f"{a}\t{b}\t{df}\t{r:.8f}\t{p:.8f}\n" for (a, b), (df, r, p) in sorted(spec["edges"].items())), encoding="utf-8")
        (f / "vectors.jsonl").write_text("".join(json.dumps({"term": t, "context": c}) + "\n"
                                                 for t, c in sorted(spec["vectors"].items())), encoding="utf-8")
        sector, _, field = key.partition("--")
        entries.append({"sector": sector, "field": field, "documents": documents, "nodes": len(spec["nodes"]),
                        "edges": len(spec["edges"]), "nonempty_vectors": 0})
    (d / "graph-manifest.json").write_text(json.dumps({"documents": documents, "min_df": 2, "fields": entries}), encoding="utf-8")


def spec(nodes, edges=None, vectors=None):
    """nodes: {term: rate}; terms ranked by rate. Default vectors: every term points at 'anchor'."""
    n = {t: (3, r) for t, r in nodes.items()}
    v = vectors if vectors is not None else {t: {"anchor": 1.0} for t in nodes}
    return {"nodes": n, "edges": edges or {}, "vectors": v}


def tree_hash(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(root)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def ranked(top=(), n=40):
    """A field's nodes: fillers with low rates, `top` terms with the highest."""
    nodes = {f"filler{i}": 0.001 * (i + 1) for i in range(n)}
    nodes.update({t: 1.0 + i for i, t in enumerate(top)})
    return nodes


class FilterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.derived = self.root / "derived"
        self.derived.mkdir()
        # 'nav' is top-rate in three web runs across three sectors; 'both' is also high in a scholarly run;
        # 'twosect' is web-high in only two sectors; 'real' is a scholarly physics term.
        for i, (run, key) in enumerate([("wayback-a", "science--physics"), ("wayback-b", "business--finance"),
                                        ("commoncrawl-c", "creative--music")]):
            make_run(self.derived, run, {key: spec(
                ranked(["nav", "both", "twosect"] if i < 2 else ["nav", "both"]),
                edges={("anchor", "nav"): (3, 0.5, 1.0), ("anchor", "real"): (3, 0.5, 1.0)},
                vectors={"nav": {"anchor": 0.6, "real": 0.8}, "real": {"nav": 0.6, "anchor": 0.8}})})
        make_run(self.derived, "arxiv", {"science--physics": spec(
            ranked(["both"]) | {"real": 2.0, "nav": 0.0005},
            edges={("anchor", "nav"): (3, 0.5, 1.0), ("anchor", "real"): (3, 0.5, 1.0), ("nav", "real"): (3, 0.5, 1.0)},
            vectors={"nav": {"anchor": 1.0}, "real": {"nav": 0.6, "anchor": 0.8}})})
        self.params = dict(ft.DEFAULTS, min_runs=3, min_sectors=3, min_web_runs=3, min_web_sectors=3, web_decile=0.9, scholarly_max=0.5)

    def out(self, name="out"):
        return self.root / name

    def go(self, name="out", **kw):
        args = dict(includes=None, superseded=(), params=self.params, web_prefixes=ft.WEB_PREFIXES,
                    scholarly=(), stop=set(), drop_empty=False, min_context=0, min_field_terms=0,
                    degenerate_below=50, max_mib=95, scope="all")
        args.update(kw)
        return ft.run_derived(self.derived, self.out(name), **args)

    def terms(self, name="out"):
        rows = [l.split("\t") for l in (self.out(name) / "filtered-terms.tsv").read_text().splitlines()[1:]]
        return rows

    def test_threshold_logic(self):
        names = md.select_sources(self.derived)
        feats = ft.collect_features(self.derived, names, self.params, ft.classify_runs(self.derived, names, ft.WEB_PREFIXES))
        b = ft.flag_boilerplate(feats, self.params)
        self.assertIn("nav", b)
        self.assertNotIn("both", b)  # also in the top decile of a scholarly run
        self.assertNotIn("twosect", b)  # web-high in only two runs
        self.assertNotIn("real", b)
        self.assertIn("runs=4", b["nav"])
        loose = ft.flag_boilerplate(feats, dict(self.params, min_web_runs=2, min_runs=2, min_sectors=2, min_web_sectors=2))
        self.assertIn("twosect", loose)
        strict = ft.flag_boilerplate(feats, dict(self.params, min_runs=5))
        self.assertEqual(strict, {})

    def test_reasons_and_outputs(self):
        r = self.go()
        rows = self.terms()
        self.assertEqual({(t[3]) for t in rows}, {"boilerplate"})
        self.assertEqual({t[0] for t in rows}, {"nav"})
        self.assertEqual({t[1] for t in rows}, {"wayback-a", "wayback-b", "commoncrawl-c", "arxiv"})
        self.assertIn("web_top_runs=3", rows[0][4])
        self.assertEqual(r["removed_by_reason_total"], {"boilerplate": 4})
        nodes = (self.out() / "wayback-a" / "science--physics" / "nodes.tsv").read_text()
        self.assertNotIn("\nnav\t", nodes)
        self.assertIn("\nboth\t", nodes)
        rep = json.loads((self.out() / "filter-report.json").read_text())
        self.assertFalse(rep["raw_text_retained"])
        self.assertTrue(rep["borderline_kept"])
        self.assertEqual(rep["sources"]["arxiv"]["reference"], True)
        self.assertEqual(rep["removed_by_scope_total"], {"non_web_runs": 1, "web_runs": 3})

    def test_scope_web_leaves_other_runs_untouched(self):
        r = self.go("w", scope="web")
        self.assertEqual({t[1] for t in self.terms("w")}, {"wayback-a", "wayback-b", "commoncrawl-c"})
        self.assertFalse((self.out("w") / "arxiv").exists())
        self.assertEqual(r["untouched_runs"], ["arxiv"])
        self.assertEqual(r["removed_by_scope_total"], {"web_runs": 3})
        self.assertEqual(r["params"]["scope"], "web")
        r = self.go("a", scope="all")
        self.assertIn("arxiv", {t[1] for t in self.terms("a")})
        self.assertTrue((self.out("a") / "arxiv" / "science--physics" / "nodes.tsv").is_file())

    def test_web_sector_breadth(self):
        d = self.root / "d2"
        d.mkdir()
        runs = [("wayback-s", "science--physics"), ("wayback-b", "business--finance"),
                ("wayback-c", "creative--music"), ("wayback-o", "society--politics")]
        for i, (run, key) in enumerate(runs):
            nodes = ranked(["furniture"] + (["topical"] if i < 2 else []))
            if i >= 2:
                nodes["topical"] = 0.002  # present but low outside its own sectors
            make_run(d, run, {key: spec(nodes)})
        make_run(d, "arxiv", {"science--physics": spec(ranked())})
        names = md.select_sources(d)
        feats = ft.collect_features(d, names, self.params, ft.classify_runs(d, names, ft.WEB_PREFIXES))
        p = dict(self.params, min_web_runs=2, min_web_sectors=3, min_runs=3, min_sectors=3)
        flagged = ft.flag_boilerplate(feats, p)
        self.assertIn("furniture", flagged)  # top decile in all four web sectors
        self.assertIn("web_top_sectors=4", flagged["furniture"])
        self.assertNotIn("topical", flagged)  # top decile in only two sectors, though in 4 runs and 4 sectors
        self.assertIn("web_top_sectors=2", ft.evidence(feats["topical"]))
        self.assertIn("topical", ft.flag_boilerplate(feats, dict(p, min_web_sectors=2)))

    def test_edges_dropped_and_vectors_renormalized(self):
        self.go()
        d = self.out() / "wayback-a" / "science--physics"
        edges = [l.split("\t")[:2] for l in (d / "edges.tsv").read_text().splitlines()[1:]]
        self.assertEqual(edges, [["anchor", "real"]])
        vecs = {json.loads(l)["term"]: json.loads(l)["context"] for l in (d / "vectors.jsonl").read_text().splitlines()}
        self.assertNotIn("nav", vecs)
        self.assertEqual(vecs["real"], {"anchor": 1.0})  # 'nav' context dropped, rest renormalized
        man = json.loads((self.out() / "wayback-a" / "graph-manifest.json").read_text())
        self.assertEqual(man["fields"][0]["edges"], 1)
        self.assertEqual(man["filtered_by"], "filter_terms.py")

    def test_empty_vector_option(self):
        make_run(self.derived, "business", {"business--finance": spec(
            {"alone": 1.0, "linked": 1.0, "other": 1.0}, vectors={"alone": {}, "linked": {"other": 1.0}, "other": {"linked": 1.0}})})
        self.go()
        self.assertNotIn("empty_vector", {t[3] for t in self.terms()})
        r = self.go("o2", drop_empty=True)
        rows = [t for t in self.terms("o2") if t[3] == "empty_vector"]
        self.assertEqual([t[0] for t in rows], ["alone"])
        self.assertEqual(r["removed_by_reason_total"]["empty_vector"], 1)
        r3 = self.go("o3", min_context=2)
        self.assertEqual(sum(t[3] == "small_context" for t in self.terms("o3") if t[1] == "business"), 2)

    def test_stoplist(self):
        r = self.go(stop={"filler3"})
        rows = [t for t in self.terms() if t[3] == "stoplist"]
        self.assertEqual({t[0] for t in rows}, {"filler3"})
        self.assertEqual(len(rows), 4)
        stop = ft.read_stoplist(HERE / "boilerplate-seed.txt")
        self.assertGreaterEqual(len(stop), 30)
        self.assertLessEqual(len(stop), 60)
        for known in ("skip", "main content", "listen"):
            self.assertNotIn(known, stop)

    def test_deterministic_untouched_and_refuses(self):
        before = tree_hash(self.derived)
        self.go("o1")
        self.go("o2")
        self.assertEqual(tree_hash(self.derived), before)
        self.assertEqual(tree_hash(self.out("o1")), tree_hash(self.out("o2")))
        with self.assertRaises(ValueError):
            self.go("o1")

    def test_size_cap_cleans_up(self):
        with self.assertRaises(ValueError):
            self.go("big", max_mib=0.00001)
        self.assertFalse(self.out("big").exists())

    def test_degenerate_and_min_field_terms(self):
        r = self.go(degenerate_below=1000, min_field_terms=1000)
        self.assertTrue(r["degenerate_fields"])
        self.assertEqual(r["fields"], [])
        self.assertTrue(r["omitted_fields"])

    def test_merged_mode(self):
        m = self.root / "merged"
        for key, sources in (("science--physics", ["wayback-a", "wayback-b", "commoncrawl-c"]),
                             ("business--finance", ["wayback-a", "wayback-b"]), ("creative--music", ["commoncrawl-c"])):
            d = m / key
            d.mkdir(parents=True)
            (d / "vectors.jsonl").write_text(json.dumps({"term": "nav", "context": {"x": 0.6, "y": 0.8}}) + "\n" +
                                             json.dumps({"term": "real", "context": {"nav": 1.0}}) + "\n")
            (d / "vector-sources.jsonl").write_text("".join(json.dumps({"term": t, "sources": [
                {"source": s, "weight": 1.0, "norm_in_source": 1.0, "context_size": 1} for s in
                (sources if t == "nav" else ["arxiv"])], "n_sources": 1}) + "\n" for t in ("nav", "real")))
        r = ft.run_merged(m, self.out("mo"), dict(self.params, min_web_runs=3), ft.WEB_PREFIXES, (), set(), False, 0, 95)
        # nav: 3 web runs, 3 sectors, no scholarly run in physics key; business/music see fewer runs but it is per-term overall
        self.assertEqual(r["boilerplate_terms"], 1)
        v = (self.out("mo") / "science--physics" / "vectors.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(x)["term"] for x in v], ["real"])
        self.assertEqual(json.loads(v[0])["context"], {})

    def test_cli(self):
        r = subprocess.run([sys.executable, str(HERE / "filter_terms.py"), "--derived", str(self.derived),
                            "--output", str(self.out("cli")), "--min-runs", "3", "--min-web-runs", "3"],
                           capture_output=True, text=True, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("boilerplate", r.stdout)


class RemovedSetTests(unittest.TestCase):
    """Complement set (--removed-output) and induced own-co-occurrence graphs."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.derived = self.root / "derived"
        self.derived.mkdir()
        self.params = dict(ft.DEFAULTS, min_runs=3, min_sectors=3, min_web_runs=3, min_web_sectors=3,
                           web_decile=0.9, scholarly_max=0.5)
        # three web runs, three sectors; n1 n2 n3 are top-rate furniture; r is an ordinary term.
        mean_rates = [(0.4, 0.1, 0.4), (0.2, 0.1, 0.4), (0.3, 0.1, 0.4)]
        for (run, key), (r12, r13, r23) in zip([("wayback-a", "science--physics"), ("wayback-b", "business--finance"),
                                                ("commoncrawl-c", "creative--music")], mean_rates):
            make_run(self.derived, run, {key: spec(
                ranked(["n1", "n2", "n3", "n4", "r"], n=80),
                edges={("n1", "n2"): (2, r12, 1.0), ("n1", "n3"): (3, r13, 1.0), ("n2", "n3"): (4, r23, 1.0),
                       ("n1", "r"): (5, 0.5, 1.0), ("filler0", "n2"): (6, 0.5, 1.0), ("filler0", "r"): (7, 0.5, 1.0)},
                vectors={"n1": {"n2": 0.6, "r": 0.8}, "n2": {"n1": 0.6, "n3": 0.8}, "n3": {"n1": 0.6, "n2": 0.8},
                         "n4": {}, "r": {"n1": 1.0}, "filler0": {"r": 1.0}})})
        make_run(self.derived, "arxiv", {"science--physics": spec(
            ranked(["r"], n=80) | {"n1": 0.0004, "n2": 0.0005, "n3": 0.0006, "n4": 0.0007},
            edges={("n1", "r"): (2, 0.5, 1.0)}, vectors={"n1": {"r": 1.0}, "r": {"n1": 1.0}})})

    def out(self, name):
        return self.root / name

    def go(self, name="f", removed=None, own=None, own_global=None, removed_global=False, scope="web", **kw):
        return ft.run_derived(self.derived, self.out(name), None, (), self.params, ft.WEB_PREFIXES, (), set(),
                              False, 0, 0, 50, 95, scope, removed and self.out(removed), removed_global,
                              own and self.out(own), own_global and self.out(own_global))

    def rows(self, path):
        return [l for l in Path(path).read_text().splitlines()[1:]]

    def test_partition_nodes_edges(self):
        r = self.go(removed="rem")
        self.assertEqual(r["fields"][0]["nodes_removed"], 4)
        for run, key in [("wayback-a", "science--physics"), ("wayback-b", "business--finance"),
                         ("commoncrawl-c", "creative--music")]:
            for name in ("nodes.tsv", "edges.tsv"):
                orig = self.rows(self.derived / run / key / name)
                kept = self.rows(self.out("f") / run / key / name)
                gone = self.rows(self.out("rem") / run / key / name)
                self.assertEqual(sorted(kept + gone), sorted(orig))
                self.assertEqual(len(set(kept) & set(gone)), 0)
            self.assertEqual((self.out("rem") / run / key / "nodes.tsv").read_text().splitlines()[0],
                             "term\tdocument_frequency\tbalanced_rate")
            self.assertEqual(len(self.rows(self.out("rem") / run / key / "edges.tsv")), 5)  # edges with a removed endpoint
        m = json.loads((self.out("rem") / "removed-manifest.json").read_text())
        self.assertEqual(m["kind"], "removed_terms")
        self.assertFalse(m["raw_text_retained"])
        self.assertIn("equal the source", m["partition"])
        self.assertEqual(json.loads((self.out("rem") / "wayback-a" / "graph-manifest.json").read_text())["kind"], "removed_terms")
        self.assertTrue((self.out("rem") / "removed-terms.tsv").is_file())

    def test_removed_vectors_are_source_bytes(self):
        self.go(removed="rem")
        src = (self.derived / "wayback-a" / "science--physics" / "vectors.jsonl").read_text().splitlines(True)
        want = [l for l in src if json.loads(l)["term"] in {"n1", "n2", "n3", "n4"}]
        got = (self.out("rem") / "wayback-a" / "science--physics" / "vectors.jsonl").read_text().splitlines(True)
        self.assertEqual(got, want)

    def test_removed_refusals_scope_determinism_untouched(self):
        before = tree_hash(self.derived)
        self.out("rem").mkdir()
        with self.assertRaises(ValueError):
            self.go("f0", removed="rem")
        self.assertFalse(self.out("f0").exists())
        self.go("f1", removed="r1", own="o1", own_global="g1", removed_global=True)
        self.go("f2", removed="r2", own="o2", own_global="g2", removed_global=True)
        for a, b in (("f1", "f2"), ("r1", "r2"), ("o1", "o2"), ("g1", "g2")):
            self.assertEqual(tree_hash(self.out(a)), tree_hash(self.out(b)), a)
        self.assertEqual(tree_hash(self.derived), before)
        self.assertFalse((self.out("r1") / "arxiv").exists())  # scope web: non-web runs left out
        self.assertFalse((self.out("o1") / "arxiv").exists())
        self.go("f3", removed="r3", scope="all")
        self.assertTrue((self.out("r3") / "arxiv" / "science--physics" / "nodes.tsv").is_file())
        for name in ("o1", "g1"):
            with self.assertRaises(ValueError):
                self.go("f4", own=name)

    def test_removed_global_sums_and_renormalizes(self):
        self.go(removed="rem", removed_global=True)
        g = self.out("rem") / "global"
        nodes = {l.split("\t")[0]: l.split("\t") for l in self.rows(g / "nodes.tsv")}
        self.assertEqual(nodes["n1"][1], str(3 * 3))
        vec = {json.loads(l)["term"]: json.loads(l)["context"] for l in (g / "vectors.jsonl").read_text().splitlines()}
        self.assertAlmostEqual(vec["n1"]["n2"], 0.6, places=6)  # three identical unit vectors -> same direction
        self.assertAlmostEqual(sum(v * v for v in vec["n1"].values()), 1.0, places=6)
        src = json.loads((g / "vector-sources.jsonl").read_text().splitlines()[0])
        self.assertEqual(src["n_contributions"], 3)
        self.assertEqual({c["run"] for c in src["contributions"]}, {"wayback-a", "wayback-b", "commoncrawl-c"})

    def test_own_induced_subgraph_and_ppmi(self):
        self.go(own="own")
        d = self.out("own") / "wayback-a" / "science--physics"
        edges = [l.split("\t") for l in self.rows(d / "edges.tsv")]
        self.assertEqual({(e[0], e[1]) for e in edges}, {("n1", "n2"), ("n1", "n3"), ("n2", "n3")})
        self.assertEqual({e[2] for e in edges}, {"2", "3", "4"})
        r12, r13, r23 = 0.4, 0.1, 0.4
        marg = {"n1": r12 + r13, "n2": r12 + r23, "n3": r13 + r23}
        total = sum(marg.values())
        want = {"n1 n2": r12, "n1 n3": r13, "n2 n3": r23}
        for a, b, _df, _r, ppmi in edges:
            p = math.log(want[f"{a} {b}"] * total / (marg[a] * marg[b]))
            self.assertAlmostEqual(float(ppmi), max(p, 0.0), places=6)
        vec = {json.loads(l)["term"]: json.loads(l)["context"] for l in (d / "vectors.jsonl").read_text().splitlines()}
        self.assertEqual(vec["n4"], {})  # isolated removed term
        self.assertNotIn("r", vec)
        for ctx in vec.values():
            if ctx:
                self.assertAlmostEqual(sum(v * v for v in ctx.values()), 1.0, places=6)
        m = json.loads((self.out("own") / "removed-own-manifest.json").read_text())
        self.assertEqual(m["kind"], "removed_terms_own_cooccurrence")
        self.assertIn("pair counts", m["method"])

    def test_own_global_sums_and_means(self):
        self.go(own_global="og")
        g = self.out("og")
        edges = {(l.split("\t")[0], l.split("\t")[1]): l.split("\t") for l in self.rows(g / "edges.tsv")}
        self.assertEqual(edges["n1", "n2"][2], str(2 * 3))  # df summed over three graphs
        self.assertAlmostEqual(float(edges["n1", "n2"][3]), (0.4 + 0.2 + 0.3) / 3)  # rate averaged
        nodes = {l.split("\t")[0]: l.split("\t") for l in self.rows(g / "nodes.tsv")}
        self.assertEqual(nodes["n1"][1], "9")
        self.assertNotIn("r", nodes)
        vec = {json.loads(l)["term"]: json.loads(l)["context"] for l in (g / "vectors.jsonl").read_text().splitlines()}
        self.assertEqual(vec["n4"], {})
        self.assertGreater(len(vec["n1"]), 0)


def write_provenance(derived, run, docs):
    (Path(derived) / run / "provenance.jsonl").write_text("".join(json.dumps(d) + "\n" for d in docs), encoding="utf-8")


def doaj_docs(n, scraped):
    return [{"id": i, "record_kind": "doaj_article_text", "fulltext_url": f"https://x.org/{i}",
             "used_fulltext": i < scraped, "warc_id": "science|engineering|x", "url": f"https://x.org/{i}"} for i in range(n)]


class ClassifyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.derived = Path(self._tmp.name) / "derived"
        self.derived.mkdir()

    def add(self, name, docs, key="science--physics"):
        make_run(self.derived, name, {key: spec(ranked())})
        if docs is not None:
            write_provenance(self.derived, name, docs)

    def test_each_source_kind(self):
        self.add("a-wayback", [{"acquisition": "wayback", "warc_id": "w1", "url": "https://a"}] * 4)
        self.add("b-cc", [{"warc_id": "<urn:uuid:CC-1>", "url": "https://b", "rights": "derived_graph_only"}] * 4)
        self.add("c-doaj-high", doaj_docs(20, 10))  # 50% scraped publisher HTML
        self.add("d-doaj-low", doaj_docs(20, 2))  # 10%: mostly abstracts
        self.add("e-jats", [{"acquisition": "europepmc", "pmcid": "PMC1", "url": "https://e"}] * 4)
        self.add("f-title", [{"record_kind": "research_title", "domain": "x"}] * 4)
        self.add("g-stm", [{"url": "https://g.org/article", "rights": "CC BY"}] * 4)
        names = md.select_sources(self.derived)
        c = ft.classify_runs(self.derived, names)
        self.assertEqual({n: c[n]["class"] for n in names}, {
            "a-wayback": "web", "b-cc": "web", "c-doaj-high": "web", "d-doaj-low": "reference",
            "e-jats": "reference", "f-title": "reference", "g-stm": "reference"})
        self.assertEqual({c[n]["basis"] for n in names}, {"metadata"})
        self.assertIn("scraped_share=0.500", c["c-doaj-high"]["evidence"])
        self.assertIn("used_fulltext", c["c-doaj-high"]["evidence"])
        self.assertEqual(ft.classify_runs(self.derived, names, web_fraction=0.05)["d-doaj-low"]["class"], "web")
        self.assertEqual(ft.classify_runs(self.derived, names, web_fraction=0.6)["c-doaj-high"]["class"], "reference")

    def test_fallback_without_metadata(self):
        self.add("wayback-x", None)
        self.add("plain", None)
        (self.derived / "empty").mkdir()
        make_run(self.derived, "empty", {"science--physics": spec(ranked())})
        write_provenance(self.derived, "empty", [])
        c = ft.classify_runs(self.derived, ["wayback-x", "plain", "empty"])
        self.assertEqual((c["wayback-x"]["class"], c["wayback-x"]["basis"]), ("web", "fallback_name_prefix"))
        self.assertEqual((c["plain"]["class"], c["plain"]["basis"]), ("reference", "fallback_name_prefix"))
        self.assertEqual(c["empty"]["basis"], "fallback_name_prefix")

    def test_overrides_win(self):
        self.add("wayback-y", [{"acquisition": "wayback"}] * 3)
        self.add("t", [{"record_kind": "research_title"}] * 3)
        c = ft.classify_runs(self.derived, ["wayback-y", "t"], web_prefixes=("t",), scholarly=("wayback-y",))
        self.assertEqual((c["wayback-y"]["class"], c["wayback-y"]["basis"]), ("reference", "override"))
        self.assertEqual((c["t"]["class"], c["t"]["basis"]), ("web", "override"))

    def test_scraped_run_does_not_shield_furniture(self):
        # neutral names: classification must come from metadata, not prefixes
        rows = [("pub-s", "science--physics", doaj_docs(10, 6)),
                ("pub-b", "business--finance", [{"warc_id": "<urn:uuid:x>"}] * 5),
                ("pub-c", "creative--music", [{"acquisition": "commoncrawl"}] * 5)]
        for name, key, docs in rows:
            make_run(self.derived, name, {key: spec(ranked(["skip to main content", "skip"], n=80))})
            write_provenance(self.derived, name, docs)
        make_run(self.derived, "clean", {"science--physics": spec(ranked(n=80) | {"skip": 0.0004})})
        write_provenance(self.derived, "clean", [{"record_kind": "research_title"}] * 5)
        names = md.select_sources(self.derived)
        params = dict(ft.DEFAULTS, min_runs=3, min_sectors=3, min_web_runs=3, min_web_sectors=3, scholarly_max=0.8)
        classes = ft.classify_runs(self.derived, names)
        self.assertEqual([n for n in names if classes[n]["class"] == "web"], ["pub-b", "pub-c", "pub-s"])
        feats = ft.collect_features(self.derived, names, params, classes)
        flagged = ft.flag_boilerplate(feats, params)
        self.assertIn("skip", flagged)  # the scraped-HTML run is web, so its high rate is evidence, not a shield
        self.assertIn("skip to main content", flagged)
        forced = ft.classify_runs(self.derived, names, scholarly=("pub-s", "clean"))
        feats2 = ft.collect_features(self.derived, names, params, forced, ("pub-s", "clean"))
        self.assertNotIn("skip", ft.flag_boilerplate(feats2, params))  # a high rate in a REAL reference run does shield


class LexiconTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.derived = self.root / "derived"
        self.derived.mkdir()
        self.params = dict(ft.DEFAULTS, min_runs=3, min_sectors=3, min_web_runs=3, min_web_sectors=3,
                           web_decile=0.9, scholarly_max=0.5)
        for run, key in [("wayback-a", "science--physics"), ("wayback-b", "business--finance"),
                         ("commoncrawl-c", "creative--music")]:
            nodes = ranked(["n1", "n2", "n3"], n=80) | {"emp": 0.00001, "stopme": 0.00002}
            make_run(self.derived, run, {key: spec(
                nodes, edges={("n1", "n2"): (2, 0.4, 1.0), ("n2", "n3"): (3, 0.3, 1.0), ("n1", "filler0"): (4, 0.2, 1.0)},
                vectors={"n1": {"n2": 0.6, "filler0": 0.8}, "n2": {"n1": 0.6, "n3": 0.8}, "n3": {"n2": 1.0},
                         "emp": {}, "stopme": {"filler0": 1.0}, "filler0": {"n1": 1.0}})})
        make_run(self.derived, "wayback-t", {"society--tiny": spec(
            {"tiny1": 0.5, "tiny2": 0.4}, edges={("tiny1", "tiny2"): (2, 0.3, 1.0)},
            vectors={"tiny1": {"tiny2": 1.0}, "tiny2": {"tiny1": 1.0}})})
        make_run(self.derived, "arxiv", {"science--physics": spec(
            ranked(["x"], n=80) | {"stopme": 0.3}, vectors={"x": {"stopme": 1.0}, "stopme": {"x": 1.0}})})

    def go(self, name, lex="lex", scope="web", stop=("stopme",), drop_empty=True, min_field_terms=5):
        return ft.run_derived(self.derived, self.root / name, None, (), self.params, ft.WEB_PREFIXES, (), set(stop),
                              drop_empty, 0, min_field_terms, 50, 95, scope, lexicon_output=self.root / lex)

    def table(self, lex="lex"):
        rows = [l.split("\t") for l in (self.root / lex / "lexicon.tsv").read_text().splitlines()]
        return rows[0], {r[0]: dict(zip(rows[0], r)) for r in rows[1:]}, [r[0] for r in rows[1:]]

    def test_every_filtered_term_once_with_all_reasons(self):
        r = self.go("f")
        header, t, order = self.table()
        removed = {l.split("\t")[0] for l in (self.root / "f" / "filtered-terms.tsv").read_text().splitlines()[1:]}
        self.assertEqual(sorted(order), sorted(set(order)))  # exactly once
        self.assertEqual(set(order), removed)
        self.assertEqual(set(order), {"n1", "n2", "n3", "stopme", "emp", "filler0", "tiny1", "tiny2"})
        self.assertIn("boilerplate", t["n1"]["reasons"])
        self.assertEqual(t["stopme"]["reasons"], "stoplist")
        self.assertEqual(t["emp"]["reasons"], "empty_vector")
        self.assertEqual(t["tiny1"]["reasons"], "tiny_field")
        self.assertEqual(t["n1"]["n_runs"], "3")
        self.assertEqual(t["n1"]["n_sectors"], "3")
        self.assertEqual(t["n1"]["document_frequency"], "9")
        self.assertEqual(t["n1"]["web_top_decile_runs"], "3")
        m = json.loads((self.root / "lex" / "lexicon-manifest.json").read_text())
        self.assertEqual(m["kind"], "filtered_term_lexicon")
        self.assertEqual(m["terms"], 8)
        self.assertEqual(m["terms_per_reason"], {"boilerplate": 3, "empty_vector": 2, "stoplist": 1, "tiny_field": 2})
        self.assertFalse(m["raw_text_retained"])
        self.assertIn("run_classification", m)
        self.assertEqual(r["lexicon"]["terms"], 8)

    def test_isolated_terms_still_have_original_vectors(self):
        self.go("f")
        _h, t, _o = self.table()
        self.assertEqual(t["n1"]["has_own_vector"], "true")
        self.assertEqual(t["stopme"]["has_own_vector"], "false")  # its only neighbour 'filler0' is kept
        self.assertEqual(t["stopme"]["has_original_vector"], "true")
        self.assertEqual(t["tiny1"]["has_own_vector"], "true")  # tiny field: both terms removed, own edge
        lex = ft.load_lexicon(self.root / "lex")
        self.assertEqual(set(lex), set(t))
        self.assertEqual(lex["stopme"]["own_vector"], {})
        self.assertEqual(lex["stopme"]["original_vector"], {"filler0": 1.0})
        self.assertEqual(lex["emp"]["original_vector"], {})
        self.assertFalse(lex["emp"]["has_original_vector"])
        self.assertEqual(lex["n1"]["reasons"], ["boilerplate"])
        self.assertAlmostEqual(sum(v * v for v in lex["n2"]["original_vector"].values()), 1.0, places=6)
        self.assertIn("emp", json.loads((self.root / "lex" / "lexicon-manifest.json").read_text())["empty_original_vector_terms"])
        nodes = [l.split("\t")[0] for l in (self.root / "lex" / "graph" / "nodes.tsv").read_text().splitlines()[1:]]
        self.assertEqual(sorted(nodes), sorted(t))

    def test_coverage_assertion_fires(self):
        self.go("f")
        lex = ft.Lexicon(ft.classify_runs(self.derived, ["arxiv"]))
        lex.terms["only"] = {"reasons": {"stoplist"}, "where": [], "sectors": set(), "runs": set(), "df": 1,
                             "web_rates": [], "ctx": {}, "sources": 0, "nonempty": 0}
        with self.assertRaises(ValueError):
            lex.write(self.root / "bad", {}, {}, 10 ** 9, {"only", "dropped"}, {})
        self.assertFalse((self.root / "bad").exists())

    def test_deterministic_refuses_untouched_scope_all(self):
        before = tree_hash(self.derived)
        self.go("f1", "l1")
        self.go("f2", "l2")
        self.assertEqual(tree_hash(self.root / "l1"), tree_hash(self.root / "l2"))
        self.assertEqual(tree_hash(self.derived), before)
        with self.assertRaises(ValueError):
            self.go("f3", "l1")
        self.assertFalse((self.root / "f3").exists())
        self.assertNotIn("arxiv", self.table("l1")[1]["stopme"]["removed_from"])
        self.go("f4", "l4", scope="all")
        t = self.table("l4")[1]
        self.assertIn("arxiv:science--physics", t["stopme"]["removed_from"])
        self.assertEqual(t["stopme"]["n_runs"], "4")
        self.assertEqual(t["x"]["reasons"], "empty_vector")  # its only context term was stop-listed


if __name__ == "__main__":
    unittest.main()
