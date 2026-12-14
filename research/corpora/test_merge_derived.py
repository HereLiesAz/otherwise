import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import merge_derived as md
from corpus_graph import Tally, render_graph

HERE = Path(__file__).resolve().parent


def tsv(path):
    rows = [l.split("\t") for l in Path(path).read_text(encoding="utf-8").splitlines()]
    return rows[0], rows[1:]


def build_source(derived, name, docs, field=("science", "physics"), min_df=2):
    """Render a real graph with render_graph from lists of (nodes, edges) documents."""
    tally = Tally()
    for nodes, edges in docs:
        tally.add((field, ("sub", "src")), set(nodes), {tuple(sorted(e)) for e in edges})
    out = Path(derived) / name
    out.mkdir(parents=True)
    render_graph(tally, out, min_df)
    return out


def write_source(derived, name, field_key, nodes, edges, documents, with_files=True):
    """Hand-written source: nodes {term: (df, rate)}, edges {(a, b): (df, rate)}."""
    d = Path(derived) / name
    f = d / field_key
    f.mkdir(parents=True)
    if with_files:
        (f / "nodes.tsv").write_text("term\tdocument_frequency\tbalanced_rate\n" + "".join(
            f"{t}\t{df}\t{r:.8f}\n" for t, (df, r) in sorted(nodes.items())), encoding="utf-8")
        (f / "edges.tsv").write_text("left\tright\tdocument_frequency\tbalanced_rate\tcontext_ppmi\n" + "".join(
            f"{a}\t{b}\t{df}\t{r:.8f}\t0.00000000\n" for (a, b), (df, r) in sorted(edges.items())), encoding="utf-8")
    sector, _, field = field_key.partition("--")
    (d / "graph-manifest.json").write_text(json.dumps({
        "documents": documents, "min_df": 2,
        "fields": [{"sector": sector, "field": field, "documents": documents}]}), encoding="utf-8")
    return d


DOCS = [({"alpha", "beta", "gamma"}, [("alpha", "beta"), ("beta", "gamma")]),
        ({"alpha", "beta", "delta"}, [("alpha", "beta"), ("alpha", "delta")]),
        ({"alpha", "beta", "gamma"}, [("alpha", "beta"), ("beta", "gamma"), ("alpha", "gamma")]),
        ({"gamma", "delta"}, [("gamma", "delta")]),
        ({"gamma", "delta"}, [("gamma", "delta")])]


class MergeDerivedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.derived = self.root / "derived"
        self.derived.mkdir()

    def out(self, name="out"):
        return self.root / name

    def two_sources(self):
        write_source(self.derived, "a", "science--physics",
                     {"x": (3, 0.2), "y": (2, 0.1), "z": (1, 0.5)},
                     {("x", "y"): (2, 0.3), ("x", "z"): (1, 0.4)}, 10)
        write_source(self.derived, "b", "science--physics",
                     {"x": (4, 0.4), "y": (1, 0.3), "w": (2, 0.2)},
                     {("x", "y"): (1, 0.5), ("w", "x"): (2, 0.1)}, 30)

    def test_sums_df_and_equal_mean(self):
        self.two_sources()
        md.merge_graphs(self.derived, self.out(), min_df=1)
        _, nodes = tsv(self.out() / "science--physics" / "nodes.tsv")
        n = {r[0]: r for r in nodes}
        self.assertEqual(n["x"][1], "7")
        self.assertAlmostEqual(float(n["x"][2]), 0.3)
        self.assertEqual(n["y"][1], "3")
        self.assertEqual(n["z"][1], "1")
        _, edges = tsv(self.out() / "science--physics" / "edges.tsv")
        e = {(r[0], r[1]): r for r in edges}
        self.assertEqual(e["x", "y"][2], "3")
        self.assertAlmostEqual(float(e["x", "y"][3]), 0.4)
        self.assertIn(("w", "x"), e)  # endpoints normalised to sorted order

    def test_documents_weighting(self):
        self.two_sources()
        md.merge_graphs(self.derived, self.out(), min_df=1, weighting="documents")
        _, edges = tsv(self.out() / "science--physics" / "edges.tsv")
        e = {(r[0], r[1]): r for r in edges}
        self.assertAlmostEqual(float(e["x", "y"][3]), (10 * 0.3 + 30 * 0.5) / 40)
        _, nodes = tsv(self.out() / "science--physics" / "nodes.tsv")
        n = {r[0]: r for r in nodes}
        self.assertAlmostEqual(float(n["x"][2]), (10 * 0.2 + 30 * 0.4) / 40)

    def test_min_df_filters_nodes_and_edges(self):
        self.two_sources()
        md.merge_graphs(self.derived, self.out(), min_df=3)
        _, nodes = tsv(self.out() / "science--physics" / "nodes.tsv")
        self.assertEqual({r[0] for r in nodes}, {"x", "y"})
        _, edges = tsv(self.out() / "science--physics" / "edges.tsv")
        self.assertEqual([(r[0], r[1]) for r in edges], [("x", "y")])

    def test_ppmi_and_vectors_recomputed(self):
        write_source(self.derived, "a", "science--physics", {"p": (2, .1), "q": (2, .1), "r": (2, .1)},
                     {("p", "q"): (2, 0.4), ("p", "r"): (2, 0.01), ("q", "r"): (2, 0.4)}, 5)
        md.merge_graphs(self.derived, self.out(), min_df=2)
        _, edges = tsv(self.out() / "science--physics" / "edges.tsv")
        total = 2 * (0.4 + 0.01 + 0.4)
        marg = {"p": 0.41, "q": 0.8, "r": 0.41}
        e = {(r[0], r[1]): float(r[4]) for r in edges}
        self.assertAlmostEqual(e["p", "q"], math.log(0.4 * total / (marg["p"] * marg["q"])), places=6)
        self.assertLess(math.log(0.01 * total / (marg["p"] * marg["r"])), 0)
        self.assertEqual(e["p", "r"], 0.0)  # pmi <= 0 yields no context weight
        for line in (self.out() / "science--physics" / "vectors.jsonl").read_text().splitlines():
            ctx = json.loads(line)["context"]
            if ctx:
                self.assertAlmostEqual(sum(v * v for v in ctx.values()), 1.0, places=6)

    def test_single_source_reproduces_render_graph(self):
        build_source(self.derived, "solo", DOCS, min_df=2)
        md.merge_graphs(self.derived, self.out(), includes=["solo"], min_df=2)
        src, dst = self.derived / "solo" / "science--physics", self.out() / "science--physics"
        for name in ("nodes.tsv", "edges.tsv"):
            h1, r1 = tsv(src / name)
            h2, r2 = tsv(dst / name)
            self.assertEqual(h1, h2)
            self.assertEqual([r[:3] for r in r1], [r[:3] for r in r2])
            for a, b in zip(r1, r2):
                for x, y in zip(a[3:], b[3:]):
                    self.assertAlmostEqual(float(x), float(y), places=5)
        v1 = (src / "vectors.jsonl").read_text().splitlines()
        v2 = (dst / "vectors.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(x)["term"] for x in v1], [json.loads(x)["term"] for x in v2])
        for line in v2:
            ctx = json.loads(line)["context"]
            if ctx:
                self.assertAlmostEqual(sum(v * v for v in ctx.values()), 1.0, places=6)

    def test_superseded_and_include(self):
        self.two_sources()
        write_source(self.derived, "old", "science--physics", {"x": (2, .1)}, {}, 3)
        names = md.select_sources(self.derived, None, ["old"])
        self.assertEqual(names, ["a", "b"])
        self.assertEqual(md.select_sources(self.derived, ["a", "old"], ["old"]), ["a", "old"])
        with self.assertRaises(ValueError):
            md.select_sources(self.derived, ["nope"])
        listing = self.root / "sup.txt"
        listing.write_text("# comment\nold  # trailing\n\n", encoding="utf-8")
        self.assertEqual(md.read_superseded(listing), ["old"])
        real = md.read_superseded(HERE / "derived-superseded.txt")
        # The real list grows as runs are replaced; require the original entries and no duplicates, not exact contents.
        self.assertTrue({"wayback-science-2026-12", "wayback-science-2026-12-https"} <= set(real))
        self.assertEqual(len(real), len(set(real)))

    def test_skips_dirs_without_files(self):
        self.two_sources()
        write_source(self.derived, "c", "science--chemistry", {}, {}, 4, with_files=False)
        m = md.merge_graphs(self.derived, self.out(), min_df=1)
        self.assertEqual(m["skipped"], ["c/science--chemistry"])
        self.assertFalse((self.out() / "science--chemistry").exists())

    def test_refuses_existing_output(self):
        self.two_sources()
        self.out().mkdir()
        with self.assertRaises(ValueError):
            md.merge_graphs(self.derived, self.out())

    def test_manifest_and_provenance(self):
        self.two_sources()
        write_source(self.derived, "c", "benchmark--crossbee", {"m": (2, .1)}, {}, 7)
        md.merge_graphs(self.derived, self.out(), min_df=1)
        m = json.loads((self.out() / "graph-manifest.json").read_text())
        self.assertEqual(m["documents"], 47)
        self.assertEqual(m["min_df"], 1)
        self.assertEqual(m["weighting"], "equal")
        self.assertFalse(m["raw_text_retained"])
        self.assertEqual(m["vector_method"], md.VECTOR_METHOD)
        self.assertEqual(sorted(m["sources"]), ["a", "b", "c"])
        self.assertEqual(m["sources"]["a"]["fields"], ["science--physics"])
        self.assertEqual(m["skipped"], [])
        self.assertTrue(any("lower bound" in x for x in m["limitations"]))
        self.assertTrue(any("counted twice" in x for x in m["limitations"]))
        fields = {(f["sector"], f["field"]): f for f in m["fields"]}
        self.assertEqual(fields["science", "physics"]["documents"], 40)
        self.assertIn(("benchmark", "crossbee"), fields)
        prov = json.loads((self.out() / "merged-sources.json").read_text())
        self.assertEqual(prov["sources"]["a"]["graph_manifest_sha256"], md.sha256_file(self.derived / "a" / "graph-manifest.json"))

    def test_deterministic(self):
        self.two_sources()
        md.merge_graphs(self.derived, self.out("o1"), min_df=1)
        md.merge_graphs(self.derived, self.out("o2"), min_df=1)
        files = sorted(p.relative_to(self.out("o1")) for p in self.out("o1").rglob("*") if p.is_file())
        self.assertTrue(files)
        for rel in files:
            self.assertEqual((self.out("o1") / rel).read_bytes(), (self.out("o2") / rel).read_bytes(), rel)

    def test_size_cap(self):
        self.two_sources()
        with self.assertRaises(ValueError):
            md.merge_graphs(self.derived, self.out(), min_df=1, max_mib=0.00001)
        self.assertFalse(self.out().exists())

    def global_sources(self):
        write_source(self.derived, "a", "science--physics", {"bank": (3, .2), "flux": (2, .1)},
                     {("bank", "flux"): (2, 0.3)}, 10)
        write_source(self.derived, "b", "creative--music", {"bank": (4, .4), "song": (2, .1)},
                     {("bank", "song"): (3, 0.5)}, 30)
        write_source(self.derived, "c", "benchmark--crossbee", {"bank": (2, .1), "bee": (2, .1)},
                     {("bank", "bee"): (2, 0.2)}, 5)

    def test_global_sum_and_blended_vector(self):
        self.global_sources()
        g = self.root / "g"
        m = md.merge_graphs(self.derived, self.out(), min_df=1, global_output=g)
        _, nodes = tsv(g / "nodes.tsv")
        n = {r[0]: r for r in nodes}
        self.assertEqual(n["bank"][1], "7")
        self.assertAlmostEqual(float(n["bank"][2]), 0.3)
        self.assertNotIn("bee", n)
        vec = {json.loads(l)["term"]: json.loads(l)["context"] for l in (g / "vectors.jsonl").read_text().splitlines()}
        self.assertIn("flux", vec["bank"])
        self.assertIn("song", vec["bank"])
        self.assertAlmostEqual(sum(v * v for v in vec["bank"].values()), 1.0, places=6)
        gm = json.loads((g / "graph-manifest.json").read_text())
        self.assertEqual(gm["contributing_fields"], ["creative--music", "science--physics"])
        self.assertEqual(gm["excluded_fields"], ["benchmark--crossbee"])
        self.assertFalse(gm["raw_text_retained"])
        self.assertEqual(gm["vector_method"], md.VECTOR_METHOD)
        self.assertTrue(any("blends" in x for x in gm["limitations"]))
        self.assertTrue((self.out() / "benchmark--crossbee").is_dir())  # per-field output unchanged

    def test_global_documents_weighting(self):
        self.global_sources()
        g = self.root / "g"
        md.merge_graphs(self.derived, self.out(), min_df=1, weighting="documents", global_output=g)
        _, nodes = tsv(g / "nodes.tsv")
        n = {r[0]: r for r in nodes}
        self.assertAlmostEqual(float(n["bank"][2]), (10 * 0.2 + 30 * 0.4) / 40)

    def test_global_benchmark_flag(self):
        self.global_sources()
        g = self.root / "g"
        md.merge_graphs(self.derived, self.out(), min_df=1, global_output=g, global_include_benchmark=True)
        _, nodes = tsv(g / "nodes.tsv")
        n = {r[0]: r for r in nodes}
        self.assertEqual(n["bank"][1], "9")
        self.assertIn("bee", n)
        gm = json.loads((g / "graph-manifest.json").read_text())
        self.assertEqual(gm["excluded_fields"], [])

    def test_global_refuses_existing_and_cap_and_deterministic(self):
        self.global_sources()
        (self.root / "g").mkdir()
        with self.assertRaises(ValueError):
            md.merge_graphs(self.derived, self.out(), min_df=1, global_output=self.root / "g")
        self.assertFalse(self.out().exists())
        md.merge_graphs(self.derived, self.out("o1"), min_df=1, global_output=self.root / "g1")
        md.merge_graphs(self.derived, self.out("o2"), min_df=1, global_output=self.root / "g2")
        for name in ("nodes.tsv", "edges.tsv", "vectors.jsonl", "graph-manifest.json"):
            self.assertEqual((self.root / "g1" / name).read_bytes(), (self.root / "g2" / name).read_bytes())
        with self.assertRaises(ValueError):
            md.merge_graphs(self.derived, self.out("o3"), min_df=1, max_mib=0.00001, global_output=self.root / "g3")
        self.assertFalse((self.root / "g3").exists())

    def test_cli(self):
        self.two_sources()
        r = subprocess.run([sys.executable, str(HERE / "merge_derived.py"), "--derived", str(self.derived),
                            "--include", "a", "--include", "b", "--output", str(self.out()), "--min-df", "1", "--mode", "graph"],
                           capture_output=True, text=True, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 field graphs", r.stdout)


def write_vectors(derived, name, field_key, vectors, documents):
    d = Path(derived) / name
    f = d / field_key
    f.mkdir(parents=True)
    (f / "vectors.jsonl").write_text("".join(json.dumps({"term": t, "context": c}) + "\n"
                                             for t, c in sorted(vectors.items())), encoding="utf-8")
    sector, _, field = field_key.partition("--")
    (d / "graph-manifest.json").write_text(json.dumps({"documents": documents, "min_df": 2, "fields": [
        {"sector": sector, "field": field, "documents": documents}]}), encoding="utf-8")


def vec(path):
    return {json.loads(l)["term"]: json.loads(l)["context"] for l in Path(path).read_text().splitlines()}


class VectorsModeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.derived = self.root / "derived"
        self.derived.mkdir()
        write_vectors(self.derived, "a", "science--physics",
                      {"x": {"p": 1.0}, "y": {"p": 0.6, "q": 0.8}, "e": {}}, 10)
        write_vectors(self.derived, "b", "science--physics", {"x": {"q": 1.0}, "z": {"r": 1.0}}, 30)
        write_vectors(self.derived, "c", "creative--music", {"x": {"s": 1.0}}, 5)
        write_vectors(self.derived, "d", "benchmark--crossbee", {"x": {"t": 1.0}}, 5)

    def out(self, name="out"):
        return self.root / name

    def test_sum_and_renormalize(self):
        md.merge(self.derived, self.out())
        v = vec(self.out() / "science--physics" / "vectors.jsonl")
        r = 1 / math.sqrt(2)
        self.assertAlmostEqual(v["x"]["p"], r, places=6)
        self.assertAlmostEqual(v["x"]["q"], r, places=6)
        for ctx in v.values():
            if ctx:
                self.assertAlmostEqual(sum(c * c for c in ctx.values()), 1.0, places=6)
        self.assertEqual(v["e"], {})

    def test_single_source_term_equals_source(self):
        md.merge(self.derived, self.out())
        v = vec(self.out() / "science--physics" / "vectors.jsonl")
        self.assertEqual(v["y"], {"p": 0.6, "q": 0.8})
        self.assertEqual(v["z"], {"r": 1.0})

    def test_documents_weighting(self):
        md.merge(self.derived, self.out(), weighting="documents")
        v = vec(self.out() / "science--physics" / "vectors.jsonl")
        n = math.sqrt(10 ** 2 + 30 ** 2)
        self.assertAlmostEqual(v["x"]["p"], 10 / n, places=6)
        self.assertAlmostEqual(v["x"]["q"], 30 / n, places=6)

    def test_audit_trail(self):
        md.merge(self.derived, self.out())
        audit = {json.loads(l)["term"]: json.loads(l) for l in
                 (self.out() / "science--physics" / "vector-sources.jsonl").read_text().splitlines()}
        self.assertEqual(audit["x"]["n_sources"], 2)
        self.assertEqual(audit["x"]["sources"][0], {"source": "a", "weight": 1.0, "norm_in_source": 1.0, "context_size": 1})
        self.assertEqual(audit["e"]["sources"][0]["norm_in_source"], 0)
        self.assertEqual(audit["z"]["n_sources"], 1)

    def test_no_graph_files_and_manifest(self):
        md.merge(self.derived, self.out())
        names = {p.name for p in self.out().rglob("*") if p.is_file()}
        self.assertNotIn("nodes.tsv", names)
        self.assertNotIn("edges.tsv", names)
        m = json.loads((self.out() / "vector-manifest.json").read_text())
        self.assertEqual(m["mode"], "vectors")
        self.assertFalse(m["raw_text_retained"])
        self.assertEqual(m["sources"]["a"]["graph_manifest_sha256"], md.sha256_file(self.derived / "a" / "graph-manifest.json"))
        f = {x["field"]: x for x in m["fields"]}["physics"]
        self.assertEqual((f["terms"], f["terms_in_1_source"], f["terms_in_2plus_sources"]), (4, 3, 1))
        self.assertTrue(any("twice" in x for x in m["limitations"]))

    def test_global_fields_and_benchmark(self):
        g = self.root / "g"
        md.merge(self.derived, self.out(), global_output=g)
        v = vec(g / "vectors.jsonl")
        self.assertEqual(set(v["x"]), {"p", "q", "s"})  # no benchmark neighbour 't'
        self.assertAlmostEqual(sum(c * c for c in v["x"].values()), 1.0, places=6)
        a = {json.loads(l)["term"]: json.loads(l) for l in (g / "vector-sources.jsonl").read_text().splitlines()}
        self.assertEqual([f["field"] for f in a["x"]["fields"]], ["creative--music", "science--physics"])
        gm = json.loads((g / "vector-manifest.json").read_text())
        self.assertEqual(gm["excluded_fields"], ["benchmark--crossbee"])
        g2 = self.root / "g2"
        md.merge(self.derived, self.out("o2"), global_output=g2, global_include_benchmark=True)
        self.assertIn("t", vec(g2 / "vectors.jsonl")["x"])

    def test_global_documents_weighting(self):
        g = self.root / "g"
        md.merge(self.derived, self.out(), weighting="documents", global_output=g)
        v = vec(g / "vectors.jsonl")["x"]
        # physics field has 40 documents, music 5; physics x vector is (p+q)/sqrt2
        n = math.sqrt(2 * (40 / math.sqrt(2)) ** 2 + 5 ** 2)
        self.assertAlmostEqual(v["s"], 5 / n, places=6)

    def test_superseded_and_include(self):
        md.merge(self.derived, self.out(), superseded=["b"])
        self.assertEqual(set(vec(self.out() / "science--physics" / "vectors.jsonl")), {"x", "y", "e"})
        md.merge(self.derived, self.out("o2"), includes=["b"])
        self.assertEqual(set(vec(self.out("o2") / "science--physics" / "vectors.jsonl")), {"x", "z"})

    def test_refuses_existing_and_cap_and_determinism(self):
        self.out().mkdir()
        with self.assertRaises(ValueError):
            md.merge(self.derived, self.out())
        (self.root / "g").mkdir()
        with self.assertRaises(ValueError):
            md.merge(self.derived, self.out("o"), global_output=self.root / "g")
        md.merge(self.derived, self.out("o1"), global_output=self.root / "g1")
        md.merge(self.derived, self.out("o2"), global_output=self.root / "g2")
        for a, b in (("o1", "o2"), ("g1", "g2")):
            for p in sorted((self.root / a).rglob("*")):
                if p.is_file():
                    self.assertEqual(p.read_bytes(), (self.root / b / p.relative_to(self.root / a)).read_bytes())
        with self.assertRaises(ValueError):
            md.merge(self.derived, self.out("o3"), max_mib=0.00001, global_output=self.root / "g3")
        self.assertFalse(self.out("o3").exists() or (self.root / "g3").exists())

    def test_cli_default_is_vectors(self):
        r = subprocess.run([sys.executable, str(HERE / "merge_derived.py"), "--derived", str(self.derived),
                            "--output", str(self.out())], capture_output=True, text=True, cwd=self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("vectors mode", r.stdout)
        self.assertTrue((self.out() / "vector-manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
