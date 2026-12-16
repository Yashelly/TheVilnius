import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from harness.ad_creatives import discover


class CreativeDiscoveryTests(unittest.TestCase):
    def test_discovers_first_party_matches_for_another_city_and_repeats_offline(self):
        website = "https://campaigns.example"
        index = f"{website}/case-studies"
        article = f"{website}/case-studies/praha-kino"
        html = {
            index: """
                <a href="/case-studies/praha-kino"><h2>Praha &amp; kino</h2></a>
                <a href="/case-studies/praha-kino#same">Praha kino</a>
                <a href="/case-studies/brno-kino">Brno kino</a>
                <a href="/contact">Praha kino contacts</a>
                <a href="https://unrelated.example/case-studies/praha-kino">Praha kino</a>
            """,
            article: "<title>Praha &amp; kino</title><article>Večerní promítání pro chodce.</article>",
        }
        cfg = {
            "version": 1, "locale": "cs-CZ", "reviewed_on": "2026-12-05", "creatives": [],
            "discovery": [{"publisher": "Fixture", "url": index, "article_path_prefix": "/case-studies/",
                           "place_terms": ["Praha"], "themes": {"cinema": ["kino"]}}],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "praha.json"
            path.write_text(json.dumps(cfg))
            cache = root / "cache"

            def download(target, url, _data, _headers):
                target.write_text(html[url], encoding="utf-8")

            with patch("harness.context.BuildContext._download", side_effect=download) as fetch:
                result = discover(path, cache)
                self.assertEqual(fetch.call_count, 1)
                self.assertEqual(discover(path, cache, offline=True), result)
                self.assertEqual(fetch.call_count, 1)
        self.assertEqual(result["indices"][0]["candidates"], [
            {"title": "Praha & kino", "url": article, "themes": ["cinema"]},
        ])


if __name__ == "__main__":
    unittest.main()
