import io
from copy import deepcopy
import json
import unittest
from datetime import date
from zipfile import ZipFile

from shapely.geometry import LineString, Polygon, box

from harness.context import ROOT
from harness.inventory import attach_area_models, attach_pilot_models, build_queue, curate, read_pilot
from harness.inventory_osm import bridge_groups, bridge_modes
from harness.inventory_transit import active_services, group_platforms


class InventoryTests(unittest.TestCase):
    def test_bridge_deck_and_parallel_ways_are_one_physical_crossing(self):
        bridge = [
            ("way/1", LineString([(0, 0), (100, 0)]), {"highway": "secondary"}),
            ("way/2", LineString([(0, 6), (100, 6)]), {"highway": "footway"}),
            ("way/3", Polygon([(0, -5), (100, -5), (100, 10), (0, 10)]), {"man_made": "bridge"}),
            ("way/4", LineString([(50, -100), (50, 100)]), {"railway": "rail", "layer": "2"}),
        ]
        identity = lambda x, y: (x, y)
        grouped = list(bridge_groups(bridge, identity, identity))
        self.assertEqual(len(grouped), 2)
        self.assertEqual({member[0] for member in grouped[0][1]}, {"way/1", "way/2", "way/3"})
        self.assertEqual(bridge_modes(grouped[0][1]), ["road", "walking"])
        self.assertEqual(bridge_modes(grouped[1][1]), ["rail"])

    def test_schedule_exceptions_apply_to_both_cancelled_and_extra_services(self):
        data = io.BytesIO()
        with ZipFile(data, "w") as archive:
            archive.writestr("calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,"
                             "sunday,start_date,end_date\nA,0,0,0,0,1,0,0,20261201,20261230\n"
                             "C,0,0,0,0,1,0,0,20261201,20261230\n")
            archive.writestr("calendar_dates.txt", "service_id,date,exception_type\nA,20261204,2\nB,20261204,1\n")
        with ZipFile(data) as archive:
            self.assertEqual(active_services(archive, date(2026, 12, 4)), {"B", "C"})

    def test_far_platforms_with_same_label_are_separate(self):
        platforms = {
            "11": {"parent_station": "", "stop_name": "Stotis", "stop_lon": "25.28", "stop_lat": "54.67"},
            "12": {"parent_station": "", "stop_name": "Stotis", "stop_lon": "25.281", "stop_lat": "54.67"},
            "13": {"parent_station": "", "stop_name": "Stotis", "stop_lon": "25.38", "stop_lat": "54.68"},
        }
        _, groups = group_platforms(platforms)
        self.assertEqual(sorted(groups.values()), [["11", "12"], ["13"]])

    def test_reconciled_stable_id_and_unmapped_review_are_explicit(self):
        mapped = {"id": "osm/way/4", "name": "Baltasis tiltas", "aliases": [], "kind": "bridge",
                  "location": [5, 5], "sources": ["osm"], "feature_ids": ["way/4"]}
        common = dict(kind="bridge", decision="individual", reason="Architectural identity.",
                      references=["https://example.test"], identity_tier="C", visual_cue="Deck.")
        shared = dict(area_id="pilot", view_id="white-bridge", candidate_id="city/white")
        reviews = [dict(common, id="city/white", name="White Bridge", location=[5, 5], feature_ids=["way/4"]),
                   dict(common, id="city/second", name="Second Bridge", location=[6, 6], shared_view=shared)]
        result = {item["id"]: item for item in curate([mapped], reviews, [("Centre", box(0, 0, 10, 10))],
                                                   [1, 1, 9, 9], lambda x, y: (x, y))}
        self.assertEqual(result["city/white"]["match_status"], "source_match")
        self.assertEqual(result["city/white"]["identity_tier"], "C")
        self.assertEqual(result["city/white"]["aliases"], ["Baltasis tiltas"])
        self.assertEqual(result["city/second"]["match_status"], "catalog_only")
        self.assertTrue(result["city/white"]["pilot"])
        self.assertEqual(result["city/second"]["review"]["shared_view"], shared)

    def test_pilot_catalog_links_preserve_scene_ids_and_identity_tiers(self):
        directory = ROOT / "configs"
        config = json.loads((directory / "vilnius-inventory.json").read_text())
        pilot, architecture, streetscape, _ = read_pilot(directory)
        candidate = {"id": "vilnius/europa", "sources": ["osm"], "feature_ids": ["way/90827111"]}
        models = attach_pilot_models([candidate], config, pilot, architecture, streetscape)
        self.assertEqual({row["view_id"] for row in models["landmark_views"]}, set(config["pilot_model_links"]))
        energy = next(row for row in models["landmark_views"] if row["view_id"] == "energy-museum")
        volumes = {entry["target"] for entry in architecture if entry.get("name", "").startswith(("Energy and Technology", "Former Power Station"))}
        self.assertEqual(len(volumes), 3)
        self.assertCountEqual(energy["scene_ids"], volumes)
        drama = next(row for row in models["landmark_views"] if row["view_id"] == "drama-theatre")
        spec = config["pilot_model_links"]["drama-theatre"]
        self.assertEqual(drama["scene_ids"], [spec["target"], *spec["additional_targets"]])
        self.assertEqual(len(set(drama["scene_ids"])), 2)
        mall = next(row for row in models["landmark_views"] if row["view_id"] == "europa-shopping-centre")
        self.assertEqual(len(mall["scene_ids"]), 2)
        self.assertTrue(set(mall["scene_ids"]).isdisjoint(r["scene_id"] for r in models["frontages"]))
        # Six frontages: the municipality's one-sided frontage was removed when its tower got its 77 m height (2026-12-15).
        self.assertEqual(len(models["frontages"]), 6)
        self.assertEqual({row["identity_tier"] for row in models["landmark_views"]}, {"C"})
        self.assertEqual({row["identity_tier"] for row in models["frontages"]}, {"B"})
        self.assertEqual(candidate["work_status"], "built_in_pilot")
        self.assertEqual(candidate["scene_id"], next(row["target"] for row in architecture if row["recipe"] == "europa"))


    def test_queue_skips_built_and_diversifies_review_with_deterministic_ties(self):
        def place(i, district, *, pilot=False, built=False):
            return dict(id=str(i), name="Shared Name", district=district, kind="museum",
                        identity_tier="C" if built else "pending", feature_ids=[f"way/{i}"],
                        pilot=pilot, work_status="built_in_pilot" if built else "candidate",
                        reason="Mapped museum.")

        sites = [place(1, "Centre", pilot=True, built=True), place(2, "Centre", pilot=True),
                 place(3, "Centre", pilot=True), place(4, "East"), place(5, "East"),
                 place(6, "West"), place(7, "Centre")]
        current = deepcopy(sites)
        curated = [{"candidates": ["1", "3"], "reason": "Owner priority."}]
        queue = build_queue(current, curated, district_limit=2)
        self.assertEqual(queue, build_queue(deepcopy(sites[::-1]), curated, district_limit=2))
        self.assertEqual([[r["id"] for r in group["candidates"]] for group in queue],
                         [["3"], ["2"], ["4", "6"]])
        self.assertEqual(queue[2]["candidates"][0]["references"], ["https://www.openstreetmap.org/way/4"])
        self.assertEqual(current[0]["work_status"], "built_in_pilot")
        self.assertEqual(current[3]["work_status"], "suggested_review")
        sites[4]["recognition_lead"] = dict(priority=1, references=["https://example.test/guide"],
                                             reason="The city photographic itinerary features this site.")
        queue = build_queue(sites, curated, district_limit=2, fill_vacancies=True)
        self.assertEqual([r["id"] for r in queue[-1]["candidates"]], ["5", "6", "7"])
        self.assertEqual(queue[-1]["candidates"][0]["significance"], "city")

    def test_queue_validates_curated_ids(self):
        with self.assertRaisesRegex(ValueError, "Unknown inventory queue candidate: missing"):
            build_queue([], [{"candidates": ["missing"], "reason": "Stale priority."}])

    def test_area_ensembles_market_and_reviewed_suggestions_leave_queue(self):
        directory = ROOT / "configs"
        config = json.loads((directory / "vilnius-inventory.json").read_text())
        rows = [dict(review, work_status="reviewed", district="sample", pilot=False,
                     review=review, feature_ids=review.get("feature_ids", [])) for review in config["reviews"]]
        models, receipts = attach_area_models(rows, config, directory)
        by_id = {model["candidate_id"]: model for model in models}
        market = by_id["vilnius/hales-market"]
        self.assertEqual((market["area_id"], market["identity_tier"]), ("stotis", "B"))
        for key in ["old-town", "lazdynai", "snipiskes"]:
            self.assertGreater(len(by_id[f"vilnius/{key}-family"]["scene_ids"]), 1)
        self.assertIn("stotis.json", receipts)
        queue = build_queue(rows, config["next_queue"])
        queued = {r["id"] for group in queue for r in group["candidates"]}
        self.assertFalse(queued.intersection(by_id))
        exclusions = {r["id"] for r in rows if r.get("selection_source_id") and r["decision"] == "background"}
        batches = [*config.get("previous_selections", []), config["selection_review"]]
        frozen = [key for batch in batches for key in batch["source_ids"]]
        self.assertEqual(len(set(frozen)), len(frozen))
        self.assertEqual(set(frozen), {r["selection_source_id"] for r in rows if r.get("selection_source_id")})
        self.assertFalse(queued.intersection(frozen))
        self.assertFalse(queued.intersection(exclusions))


if __name__ == "__main__":
    unittest.main()
