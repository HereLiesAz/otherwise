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
        feats = ft.collect_features(self.derived, names, self.params, ft.WEB_PREFIXES, ())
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
        feats = ft.collect_features(d, names, self.params, ft.WEB_PREFIXES, ())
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


if __name__ == "__main__":
    unittest.main()
