import unittest

from shapely.geometry import Point, box

from harness.education import duplicate_shells
from harness.education_inventory import catalog


class EducationMatching(unittest.TestCase):
    def test_sites_and_teaching_footprints_are_separate(self):
        campus = box(25, 54, 25.01, 54.01)
        block = box(25.001, 54.001, 25.006, 54.004)
        wing = box(25.007, 54.007, 25.009, 54.009)
        sites = {"way/1": (campus, {"amenity": "university", "name": "Campus"}),
                 "node/2": (Point(25.1, 54.1), {"amenity": "kindergarten", "name": "Daycare"})}
        buildings = {"way/3": (block, {"building": "yes"}), "way/4": (wing, {"building": "yes"}),
                     "way/5": (box(25.09, 54.09, 25.11, 54.11), {"building": "yes"})}
        result = catalog(sites, buildings)
        self.assertEqual(len(result["sites"]), 2)
        self.assertEqual([(r["osm"], r["match"]) for r in result["buildings"]],
                         [("way/3", "largest-building-in-parcel")])
        buildings["way/4"][1]["building"] = "university"
        self.assertEqual([r["osm"] for r in catalog(sites, buildings)["buildings"]], ["way/4"])

    def test_same_host_across_source_districts_keeps_the_reviewed_building(self):
        def host(key):
            return None, {"id": key, "properties": {"education": {"footprint": "way/12"}}}
        features = [host("cadastral"), host("osm")]
        self.assertEqual(duplicate_shells(features, set()), {"osm"})
        self.assertEqual(duplicate_shells(features, {"osm"}), {"cadastral"})
