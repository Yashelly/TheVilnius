import unittest

from harness.architecture_discovery import AtlasIndex, mapped_channels, reconcile_atlas
from harness.inventory import build_queue


class ArchitecturalDiscoveryTests(unittest.TestCase):
    def test_atlas_only_reads_card_facts(self):
        parser = AtlasIndex("https://example.com/atlasas/")
        parser.feed('<div class="atlas-list-item" data-date="2016,2025">'
                    '<a href="house/"><div><h2>A &amp; B</h2></div>'
                    '<div class="atlas-list-item-text">Parko g. 3 <span>2016–2025</span></div>'
                    '</a></div>')
        entry, = parser.entries.values()
        self.assertEqual(entry, dict(name="A & B", address="Parko g. 3", editions=["2016", "2025"],
                                     url="https://example.com/atlasas/house/"))

    def test_ambiguous_names_and_conflicting_addresses_stay_unresolved(self):
        rows = [dict(id=str(n), name="House", aliases=[], mapped_addresses=["Parko gatvė " + str(n)])
                for n in (1, 2)]
        entry = dict(name="House", address="Parko g. 2", url="https://example.com/house")
        match, = reconcile_atlas([entry], rows)
        self.assertEqual((match["candidate_id"], match["status"]), ("2", "exact_name_and_address"))
        self.assertNotIn("discovery_sources", rows[0])
        entry["address"] = "Parko g. 9"
        self.assertEqual(reconcile_atlas([entry], rows)[0]["status"], "needs_location_review")
        for r in rows:
            del r["mapped_addresses"]
        self.assertEqual(reconcile_atlas([entry], rows)[0]["status"], "needs_location_review")

    def test_two_tours_in_one_tower_keep_both_sources_and_one_candidate(self):
        rows = [dict(id="osm/way/123", name="Tower", aliases=[], feature_ids=["way/123"])]
        tours = [dict(name="Studio " + n, address="Birutės g. 3", url="https://example.com/" + n)
                 for n in ("A", "B")]
        links = {e["url"]: dict(feature_id="way/123", evidence="Same tower " + e["name"]) for e in tours}
        report = reconcile_atlas(tours, rows, links)
        self.assertEqual({e["candidate_id"] for e in report}, {"osm/way/123"})
        self.assertEqual([e["status"] for e in report], ["reviewed_feature"] * 2)
        self.assertEqual(rows[0]["discovery_channels"], ["architecture_atlas"])
        self.assertEqual(len(rows[0]["discovery_sources"]), 2)
        self.assertNotEqual(report[0]["evidence"], report[1]["evidence"])

    def test_queue_represents_three_channels_within_existing_capacity(self):
        def place(i, district, pilot, channel):
            return dict(id=str(i), name="Site " + str(i), aliases=[], district=district, pilot=pilot,
                        identity_tier="pending", work_status="candidate", kind="museum" if not channel else "mall",
                        feature_ids=["way/" + str(i)], discovery_channels=[channel] if channel else [],
                        reason="Mapped destination.")

        rows = [place(1, "Centre", True, "architecture_atlas"), place(2, "Centre", True, ""),
                place(3, "West", False, "shopping_centre"), place(4, "East", False, "church"),
                place(5, "West", False, ""), place(6, "East", False, "")]
        queue = build_queue(rows, [], 1, 2, ["architecture_atlas", "church", "shopping_centre"])
        self.assertEqual([len(g["candidates"]) for g in queue], [1, 2])
        self.assertEqual({r["id"] for g in queue for r in g["candidates"]}, {"1", "3", "4"})
        self.assertFalse(mapped_channels(dict(shop="supermarket", landuse="retail")))
        self.assertFalse(mapped_channels(dict(amenity="place_of_worship", religion="jewish")))
