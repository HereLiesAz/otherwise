import tempfile
import unittest
from pathlib import Path

import save_graphs as sg


SAMPLE = {
    "nodes.tsv": "term\tdocument_frequency\tbalanced_rate\nwave\t2\t0.5\n",
    "edges.tsv": "left\tright\tdocument_frequency\tbalanced_rate\tcontext_ppmi\nwave\techo\t2\t0.5\t1.0\n",
    "vectors.jsonl": '{"term": "wave", "context": {"echo": 1.0}}\n',
}


def graph(root, extra=None):
    root = Path(root)
    (root / "science--physics").mkdir(parents=True)
    for name in ("nodes.tsv", "edges.tsv", "vectors.jsonl"):
        (root / "science--physics" / name).write_text(SAMPLE[name], encoding="utf-8")
    (root / "graph-manifest.json").write_text("{}", encoding="utf-8")
    (root / "provenance.jsonl").write_text("", encoding="utf-8")
    for rel in extra or []:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("x", encoding="utf-8")
    return root


class SaveGraphTests(unittest.TestCase):
    def test_saves_a_merged_graph_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, derived = graph(Path(tmp) / "src"), Path(tmp) / "derived"
            destination, count = sg.save(src, "cc-2026", derived)
            self.assertEqual(count, 5)
            self.assertTrue((destination / "science--physics" / "nodes.tsv").is_file())
            with self.assertRaises(ValueError):
                sg.save(src, "cc-2026", derived)
            sg.save(src, "cc-2026", derived, replace=True)

    def test_the_collectors_run_manifest_is_skipped_not_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, derived = graph(Path(tmp) / "src", ["manifest.json"]), Path(tmp) / "derived"
            self.assertNotIn(Path("manifest.json"), sg.check(src))
            destination, count = sg.save(src, "ai-2026", derived)
            self.assertEqual(count, 5)
            self.assertFalse((destination / "manifest.json").exists())
            # only that exact top-level file is skipped; a nested one is still refused
            with self.assertRaises(ValueError):
                sg.check(graph(Path(tmp) / "nested", ["science--physics/manifest.json"]))

    def test_rejects_unexpected_files_and_non_graphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for extra in (["notes.txt"], ["science--physics/book.txt"], ["a/b/c.tsv"], ["Bad Dir/nodes.tsv"]):
                with self.assertRaises(ValueError, msg=extra):
                    sg.check(graph(Path(tmp) / ("g" + str(abs(hash(extra[0])))), extra))
            empty = Path(tmp) / "empty"
            empty.mkdir()
            with self.assertRaises(ValueError):
                sg.check(empty)

    def test_source_text_is_refused_wherever_it_hides(self):
        text = "the quick brown fox jumps over the lazy dog " * 40
        leaks = {
            "science--physics/nodes.tsv": SAMPLE["nodes.tsv"] + text + "\t1\t0.1\n",
            "science--physics/edges.tsv": SAMPLE["edges.tsv"] + "a\tb\t1\t0.1\t" + text + "\n",
            "science--physics/vectors.jsonl": '{"term": "a", "context": {}, "page": "x"}\n',
            "provenance.jsonl": '{"id": "1", "body": "page"}\n',
        }
        for name, body in {**leaks, "provenance.jsonl ": '{"title": "%s"}\n' % text}.items():
            with tempfile.TemporaryDirectory() as tmp:
                src = graph(Path(tmp) / "src")
                (src / name.strip()).write_text(body, encoding="utf-8")
                with self.assertRaises(ValueError, msg=name):
                    sg.check(src)

    def test_every_committed_graph_passes(self):
        derived = Path(__file__).resolve().parent.parent / "research" / "corpora" / "derived"
        for path in derived.glob("*/**/*"):
            if path.name in ("nodes.tsv", "edges.tsv", "vectors.jsonl", "provenance.jsonl"):
                sg.check_contents(path)

    def test_rejects_oversized_files_and_bad_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = graph(Path(tmp) / "src")
            with open(src / "provenance.jsonl", "wb") as f:
                f.truncate(sg.LIMIT + 1)
            with self.assertRaises(ValueError):
                sg.check(src)
            for name in ("../x", "A", "", "a b"):
                with self.assertRaises(ValueError):
                    sg.save(graph(Path(tmp) / ("n" + str(len(name)) + name.replace("/", "_"))), name, Path(tmp) / "d")


if __name__ == "__main__":
    unittest.main()
