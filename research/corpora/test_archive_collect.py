import io
import unittest

from archive_collect import wet_records, collect, classify, index_documents


class ArchiveTests(unittest.TestCase):
    def test_wet_byte_length_and_truncation(self):
        body = "café".encode()
        raw = (b"WARC/1.0\r\nWARC-Type: conversion\r\nWARC-Target-URI: https://example.org/a\r\n"
               b"Content-Length: 5\r\n\r\n" + body + b"\r\n\r\n")
        self.assertEqual(list(wet_records(io.BytesIO(raw)))[0][1], "café")
        with self.assertRaises(ValueError):
            list(wet_records(io.BytesIO(raw[:-5])))

    def test_host_boundary(self):
        rows = [{"host": "example.org", "path": "/science/"}]
        self.assertIsNone(classify("https://evil-example.org/science/a", rows))
        self.assertEqual(classify("https://example.org/science/a", rows), rows[0])
        self.assertIsNone(classify("https://example.org/science-fiction/", rows))

    def test_field_normalization_and_document_presence(self):
        docs = []
        for field, source, texts in [
            ("physics", "a", ["wave wave", "wave"]),
            ("physics", "b", ["other"]),
            ("music", "c", ["wave", "wave"]),
        ]:
            for text in texts:
                docs.append(dict(sector="test", field=field, subfield="general", source=source, text=text))
        result = {r["term"]: r for r in index_documents(docs)}
        self.assertEqual(result["wave"]["field_rates"], "test:music=1.00000000|test:physics=0.50000000")

    def test_exact_duplicate_and_quota(self):
        row = dict(host="example.org", path="/", sector="science", field="biology",
                   subfield="general", rights="review_required")
        h = {"warc-target-uri": "https://example.org/a", "warc-identified-content-language": "eng"}
        text = "biology " * 100
        self.assertEqual(len(list(collect([(h, text), (h, text), (h, "physics " * 100)], [row], 1))), 1)


if __name__ == "__main__":
    unittest.main()
