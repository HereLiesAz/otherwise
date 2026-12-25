import unittest

import tempfile
import zipfile
from pathlib import Path

from translate_en import (INDEX, MAX_LANGUAGES, REQUIREMENTS, SameHostRedirects, Translator, Unavailable, chunks,
                          download, extract_model)


class TranslateTests(unittest.TestCase):
    def test_chunks_respect_size_and_keep_every_word(self):
        text = "One two three. Four five six! " * 40 + "x" * 1000
        pieces = chunks(text, 100)
        self.assertTrue(all(len(p) <= 100 for p in pieces))
        self.assertEqual("".join(" ".join(pieces).split()), "".join(text.split()))

    def test_model_downloads_are_https_on_the_model_host_only(self):
        for bad in ("http://argos-net.com/v1/m.argosmodel", "https://example.org/m.argosmodel", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=bad):
                download(bad, None)

    def test_archive_members_cannot_leave_the_model_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for bad in ("pkg/model/../../../escaped", "pkg/model/../../escaped"):
                with zipfile.ZipFile(tmp / "a.zip", "w") as z:
                    z.writestr(bad, "x")
                with self.assertRaises(ValueError, msg=bad):
                    extract_model(tmp / "a.zip", tmp / "a" / "b")
                self.assertEqual([p.name for p in tmp.rglob("escaped")], [], bad)
            with zipfile.ZipFile(tmp / "ok.zip", "w") as z:
                z.writestr("pkg/model/model.bin", "x")
                z.writestr("pkg/README.md", "x")
            extract_model(tmp / "ok.zip", tmp / "root")
            self.assertEqual([p.relative_to(tmp / "root").as_posix() for p in (tmp / "root").rglob("*") if p.is_file()],
                             ["model/model.bin"])

    def test_redirects_off_the_model_host_are_refused(self):
        with self.assertRaises(ValueError):
            SameHostRedirects().redirect_request(None, None, 302, "", {}, "https://example.org/m")

    def test_index_and_dependencies_are_pinned(self):
        self.assertRegex(INDEX, r"/[0-9a-f]{40}/index\.json$")
        entries = [b for b in REQUIREMENTS.read_text().replace("\\\n", " ").splitlines() if b and not b.startswith("#")]
        self.assertTrue(entries and all("==" in e and "--hash=sha256:" in e for e in entries))

    def test_models_are_loaded_once_per_language_and_capped(self):
        loads = []

        def loader(code):
            loads.append(code)
            return lambda text: f"[{code}] {text}"

        t = Translator(loader=loader, detect=lambda text: "de")
        self.assertEqual(t.translate("a", "de"), "[de] a")
        t.translate("b", "de")
        self.assertEqual(loads, ["de"])
        for n in range(MAX_LANGUAGES - 1):
            t.translate("x", f"l{n}")
        with self.assertRaises(Unavailable):
            t.translate("x", "one-too-many")

    def test_long_text_is_truncated_before_translation(self):
        t = Translator(loader=lambda code: len, detect=lambda text: "de")
        self.assertEqual(t.translate("a" * 100_000, "de"), 20_000)


if __name__ == "__main__":
    unittest.main()
