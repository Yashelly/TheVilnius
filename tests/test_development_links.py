"""The paired viewer can use additional modules without changing the release pin."""

import unittest

from scripts.tyaicoon import ROOT, shared_paths


class DevelopmentLinks(unittest.TestCase):
    def setUp(self):
        self.rules = (ROOT / ".gitignore").read_text().splitlines()

    def test_pinned_engine_keeps_the_release_links(self):
        original = shared_paths(self.rules, ["game/src/main.js"], False)
        self.assertNotIn("game/src/contemporary.js", original)
        self.assertEqual(original, shared_paths(self.rules, ["game/src/main.js"], True))

    def test_extra_links_require_development_and_explicit_review(self):
        sources = ["game/src/main.js", "game/src/contemporary.js"]
        with self.assertRaisesRegex(SystemExit, "contemporary"):
            shared_paths(self.rules, sources, False)
        linked = shared_paths(self.rules, sources, True)
        self.assertIn("harness/fabric_rules.json", linked)
        self.assertNotIn("game/src/city-settings.js", linked)
        with self.assertRaisesRegex(SystemExit, "unreviewed"):
            shared_paths(self.rules, sources + ["game/src/unreviewed.js"], True)
