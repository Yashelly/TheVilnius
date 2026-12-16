import json
from pathlib import Path
import unittest

from harness.night_lighting import inventory

PROFILE = json.loads((Path(__file__).parents[1] / "configs/vilnius-night-lighting-profile.json").read_text())


def building(id_, district="Senamiestis", **tags):
    extra = {k: tags.pop(k) for k in ("height_m", "area_m2", "landmark", "footprint", "osm", "point") if k in tags}
    return dict(id=id_, kind="building", tags=tags, district=district, area_m2=extra.pop("area_m2", 800), **extra)


class NightLightingTests(unittest.TestCase):
    def test_reviewed_entry_wins_over_rules(self):
        town_hall = building("osm-way-111866535", osm="way/111866535", building="civic", heritage="1")
        record = inventory([town_hall], PROFILE)["records"][0]
        self.assertEqual(record["status"], "documented")
        self.assertEqual(record["rule"], "reviewed")
        self.assertIn("operator-2021", record["sources"])

    def test_housing_gets_nothing_even_when_tall(self):
        tower = building("t", building="apartments", height_m=95, name="Tower")
        self.assertEqual(inventory([tower], PROFILE)["records"], [])

    def test_church_is_estimated_and_softer_than_documented(self):
        church = building("c", building="church", amenity="place_of_worship", name="Šv. Kotrynos bažnyčia")
        anne = building("a", osm="way/387669997", building="church")
        records = {r["id"]: r for r in inventory([church, anne], PROFILE)["records"]}
        self.assertEqual(records["c"]["status"], "estimated")
        self.assertLess(records["c"]["strength"], records["a"]["strength"])

    def test_public_building_needs_landmark_tier(self):
        plain = building("p", building="government")
        tagged = building("q", building="government", wikidata="Q1")
        authored = building("r", building="university", landmark=True)
        ids = {r["id"] for r in inventory([plain, tagged, authored], PROFILE)["records"]}
        self.assertEqual(ids, {"q", "r"})

    def test_signage_and_crown(self):
        mall = building("m", shop="mall", name="Akropolis", area_m2=40000, height_m=20)
        office = building("o", building="office", name="Europa", area_m2=2000, height_m=129)
        records = {r["id"]: r for r in inventory([mall, office], PROFILE)["records"]}
        self.assertEqual(records["m"]["lit"], "signage")
        self.assertEqual(records["o"]["lit"], "crown")

    def test_narrowed_rules_skip_tenants_shrines_platforms_and_offices(self):
        # Follow-up 3: the misfires the report named. Each first object is lit, the rest are not.
        church = building("w1", building="church", amenity="place_of_worship", name="Šv. Jono bažnyčia")
        bagels = building("w2", building="synagogue", shop="bakery", name="Beigelių krautuvėlė")
        station = building("w3", building="chapel", amenity="place_of_worship", historic="wayside_shrine", name="XXXIV stotelė")
        hotel = building("s1", building="hotel", tourism="hotel", name="Hotel", area_m2=1800)
        ministry = building("s2", building="office", office="government", shop="mall", name="Ministerija", area_m2=3000)
        school = building("s3", building="commercial", amenity="school", name="Mokykla", area_m2=2400)
        small = building("s4", building="retail", shop="supermarket", name="Maxima", area_m2=2000)
        large = building("s5", building="retail", shop="supermarket", name="Maxima XXX", area_m2=3400)
        tv = dict(id="t1", kind="tower", tags={"man_made": "communications_tower", "name": "TV", "height": "326"}, district="Karoliniškės")
        deck = dict(id="t2", kind="tower", tags={"man_made": "tower", "name": "Aikštelė", "tourism": "viewpoint", "height": "12"},
                    district="Naujininkai")
        nameonly = dict(id="t3", kind="tower", tags={"man_made": "tower", "name": "Bokštas"}, district="Antakalnis")
        objects = [church, bagels, station, hotel, ministry, school, small, large, tv, deck, nameonly]
        ids = {r["id"] for r in inventory(objects, PROFILE)["records"]}
        self.assertEqual(ids, {"w1", "s1", "s5", "t1"})

    def test_bridges_monuments_and_named_reviews(self):
        bridge = dict(id="b", kind="bridge", tags={"name": "Žvėryno tiltas", "man_made": "bridge"}, area_m2=900,
                      district="Žvėrynas")
        angel = dict(id="u", kind="monument", tags={"name": "Užupio angelas", "historic": "monument"}, district="Senamiestis")
        stone = dict(id="s", kind="monument", tags={"historic": "memorial"}, district="Senamiestis")
        result = inventory([bridge, angel, stone], PROFILE)
        records = {r["id"]: r for r in result["records"]}
        self.assertEqual(records["b"]["status"], "documented")
        self.assertEqual(records["b"]["lit"], "railing")
        self.assertEqual(records["u"]["status"], "documented")
        self.assertNotIn("s", records)
        self.assertIn("Vilnius Town Hall", result["unmatched_reviews"])

    def test_summary_counts_per_district_and_status(self):
        objects = [building("c1", building="church", amenity="place_of_worship"),
                   building("c2", building="church", amenity="place_of_worship", district="Antakalnis"),
                   building("x", osm="way/112746040", building="yes")]
        summary = inventory(objects, PROFILE)["summary"]
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["by_status"]["observed"], 1)
        self.assertEqual(summary["districts"]["Senamiestis"]["total"], 2)
        self.assertEqual(summary["top_districts"][0]["district"], "Senamiestis")

    def test_one_record_per_footprint_and_no_tower_point_beside_a_lit_building(self):
        a = building("a", footprint="f1", building="church", amenity="place_of_worship", point=[25.0, 54.0])
        b = building("b", footprint="f1", building="office", name="X", area_m2=5000, height_m=90, point=[25.0, 54.0])
        tower = dict(id="t", kind="tower", tags={"name": "Bell tower", "man_made": "tower", "height": "40"}, point=[25.0001, 54.0001])
        far = dict(id="u", kind="tower", tags={"name": "TV", "man_made": "tower", "height": "326"}, point=[25.1, 54.1])
        records = inventory([a, b, tower, far], PROFILE)["records"]
        self.assertEqual(sorted(r["id"] for r in records), ["a", "u"])  # equal evidence: the stronger light


if __name__ == "__main__":
    unittest.main()
