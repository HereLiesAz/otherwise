import json
import unittest
from urllib.error import HTTPError, URLError

from archive_collect import collect
from wayback_collect import Archive, ArchiveRedirect, captures, capture_date, cdx_url, parse_cdx, replay_url, sample_captures

SOURCE = dict(host="example.org", path="/science/", sector="science", field="physics",
              subfield="quantum", rights="review_required")
HEADER = ["timestamp", "original", "mimetype", "statuscode", "digest"]


def row(ts, url, digest="D"):
    return [ts, url, "text/html", "200", digest]


class WaybackTests(unittest.TestCase):
    def test_cdx_scope_and_filters(self):
        url = cdx_url(SOURCE, 50, "2010")
        for part in ("url=example.org%2Fscience%2F", "matchType=prefix", "statuscode%3A200",
                     "mimetype%3Atext%2Fhtml", "collapse=digest", "limit=50", "from=2010"):
            self.assertIn(part, url)
        self.assertEqual(parse_cdx(""), [])

    def test_sampling_spreads_years_and_deduplicates_urls(self):
        rows = parse_cdx(json.dumps([HEADER,
            row("20050101000000", "https://example.org/science/a"),
            row("20050202000000", "https://example.org/science/b"),
            row("20150101000000", "https://example.org/science/c"),
            row("20150303000000", "https://example.org/science/a"),
            row("20150404000000", "http://example.org/science/insecure")]))
        picked = sample_captures(rows, 2)
        self.assertEqual([r["original"][-1] for r in picked], ["a", "c"])

    def test_replay_is_unmodified_capture(self):
        r = dict(timestamp="20150101000000", original="https://example.org/science/a")
        self.assertEqual(replay_url(r), "https://web.archive.org/web/20150101000000id_/https://example.org/science/a")
        self.assertEqual(capture_date("20150101000000"), "2015-01-01T00:00:00+00:00")

    def test_redirects_stay_inside_archive(self):
        handler = ArchiveRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, "https://evil.example/x"))

    def test_records_feed_collector_and_failures_are_recorded(self):
        body = json.dumps([HEADER, row("20050101000000", "https://example.org/science/a"),
                           row("20150101000000", "https://example.org/science/b", "E")])

        def fetch(url):
            if url.endswith("/b"):
                raise HTTPError(url, 403, "blocked", {}, None)
            return "text/html", '<html lang="en"><p>' + "quantum wave " * 100 + "</p></html>"

        failures, stats = [], {}
        records = captures([SOURCE], "physics", lambda u: body, fetch, 5, failures, stats=stats)
        docs = list(collect(records, [SOURCE], 5))
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["date"], "2005-01-01T00:00:00+00:00")
        self.assertEqual(failures[0]["timestamp"], "20150101000000")
        self.assertEqual(stats, {"sources_queried": 1, "captures_selected": 2, "pages_yielded": 1})
        with self.assertRaises(ValueError):
            list(captures([SOURCE], "missing", lambda u: body, fetch, 5, []))


    def test_transient_timeouts_are_retried_then_raised(self):
        client = Archive(delay=1.0)
        client.delay = 0
        client.backoff = 0
        calls = []

        class Opener:
            def open(self, request, timeout):
                calls.append(1)
                raise URLError("timed out")

        client.opener = Opener()
        with self.assertRaises(URLError):
            client.get("https://web.archive.org/x")
        self.assertEqual(len(calls), 5)


if __name__ == "__main__":
    unittest.main()
