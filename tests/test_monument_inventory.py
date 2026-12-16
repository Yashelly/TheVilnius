import unittest

from harness.monument_inventory import add_occurrence, classify


class MonumentReviewTests(unittest.TestCase):
    def test_overlap_preserves_distinct_scene_decisions(self):
        records = {}
        add_occurrence(records, "node/1", {"decision": "insufficient"}, "west")
        add_occurrence(records, "node/1", {"decision": "detail"}, "pilot")
        self.assertEqual(len(records), 1)
        self.assertEqual(set(records["node/1"]["occurrences"]), {"west", "pilot"})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            add_occurrence(records, "node/1", {}, "west")

    def test_existing_sculpture_has_one_host(self):
        status, _, _ = classify({}, None, dict(host="theatre", reason="Entrance figures", sources=[]))
        self.assertEqual(status, "detail")

    def test_unresolved_wall_is_not_a_freestanding_model(self):
        status, _, _ = classify({"properties": {"public_art": "plaque"}}, None, {})
        self.assertEqual(status, "insufficient")
