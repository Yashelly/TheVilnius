import unittest
from types import SimpleNamespace
from unittest.mock import patch

from shapely.geometry import Point, Polygon, mapping, shape

from harness.vegetation import UNPROJECT, build_vegetation


def coordinate(x, y=0):
    return list(UNPROJECT(581000 + x, 6061000 + y))


def record(oid, x, taxon=1, condition=1, date=1600000000000, height=8, diameter=25):
    lon, lat = coordinate(x)
    return {"attributes": dict(OBJECTID=oid, INV_DATA=date, BUKLE=condition, RUSIS=taxon,
                               AUKSTIS=height, DIAMETRAS=diameter), "geometry": {"x": lon, "y": lat}}


def osm(node, x, **tags):
    return {"id": f"osm-node-{node}-tree-0", "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coordinate(x)},
            "properties": dict(kind="tree", osmId=node, **tags)}


def polygon(left, right, hole=False):
    def ring(a, b):
        return [coordinate(a, a), coordinate(b, a), coordinate(b, b), coordinate(a, b)]
    return mapping(Polygon(ring(left, right), [ring(10, 30)] if hole else []))


def build(records=(), mapped=(), covers=(), buildings=(), review=None):
    domains = {"RUSIS": {1: "Mažalapė liepa"}}
    w, s = coordinate(-100, -100)
    e, n = coordinate(100, 100)
    context = SimpleNamespace(bbox=[w, s, e, n], config={"vegetation_source": "vilnius"})
    if review:
        context.config["tree_clearance"] = review
    with patch("harness.vegetation.inventory", return_value=(records, domains)):
        trees, metrics, sources = build_vegetation(context, {"features": mapped}, {"features": buildings},
                                                   {"features": covers})
    return {f["id"]: f for f in trees["features"]}, metrics


class VegetationTests(unittest.TestCase):
    def test_reviewed_street_conflicts_use_trunks_and_keep_unreviewed_trees(self):
        street = {"id": "drive", "geometry": {"type": "LineString",
                  "coordinates": [coordinate(0, -8), coordinate(0, 8)]},
                  "properties": {"kind": "road", "width": 3.5}}
        rows = [record(1, 0), record(2, 1.8), record(3, 2.2), record(4, -1)]
        original, stats = build(rows, [street])
        self.assertNotIn("streetConflicts", stats)
        review = {"drive": ["vilnius-tree-1", "vilnius-tree-2", "vilnius-tree-3"]}
        trees, stats = build(rows, [street], review=review)
        self.assertEqual(set(trees), {"vilnius-tree-3", "vilnius-tree-4"})
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["footprintOrWaterConflicts"], 0)
        self.assertEqual(stats["streetConflicts"][0]["coordinates"],
                         original["vilnius-tree-1"]["geometry"]["coordinates"])
        street["properties"]["width"] = 2
        trees, _ = build(rows, [street], review=review)
        self.assertIn("vilnius-tree-2", trees)

    def test_clearance_rejects_non_ground_or_unknown_streets(self):
        review = {"path": ["vilnius-tree-1"]}
        with self.assertRaisesRegex(ValueError, "Unknown tree clearance"):
            build(review=review)
        for flag in ("tunnel", "bridge"):
            path = {"id": "path", "geometry": {"type": "LineString",
                    "coordinates": [coordinate(-5), coordinate(5)]},
                    "properties": {"kind": "path", "width": 2, flag: True}}
            with self.assertRaisesRegex(ValueError, "ground street"):
                build([record(1, 0)], [path], review=review)

    def test_flagged_nursery_heights_preserve_survey_record(self):
        trees, metrics = build([record(1, 0, taxon=9, height=175, diameter=2),
                                record(2, 20, taxon=85, height=40, diameter=2)],
                               [osm(24, 20, height="2.1")])
        young = trees["vilnius-tree-1"]["properties"]
        self.assertEqual((young["height_m"], young["evidence"]["height"], young["flaggedInventoryHeightM"]),
                         (1.1, "Estimated", 175))
        second = trees["osm-node-24-tree-0"]["properties"]
        self.assertEqual((second["height_m"], second["dimensionSources"]["height"]), (2.1, "osm"))
        self.assertEqual(metrics["flaggedInventoryHeights"], 2)

    def test_inventory_match_keeps_osm_id_and_measured_dimensions(self):
        trees, metrics = build([record(7, 0)], [osm(2, 0.6, height="5", diameter_crown="4 m")])
        self.assertEqual(list(trees), ["osm-node-2-tree-0"])
        props = trees["osm-node-2-tree-0"]["properties"]
        self.assertEqual((props["inventoryId"], props["osmId"], props["form"]), (7, 2, "lime"))
        self.assertEqual((props["height_m"], props["trunk_diameter_m"], props["crown_diameter_m"]), (8, .25, 4))
        self.assertEqual(props["dimensionSources"], {"height": "municipal", "trunk": "municipal", "crown": "osm"})
        self.assertEqual(metrics["matched"], 1)

    def test_ambiguity_keeps_adjacent_inventory_stems_without_extra_osm_stem(self):
        trees, metrics = build([record(8, 2), record(9, -2)], [osm(1, 0)])
        self.assertEqual(len(trees), 2)
        self.assertEqual(metrics["ambiguousCandidates"], [{"osmId": 1, "inventoryIds": [8, 9]}])

    def test_latest_colocated_stump_shrub_and_removed_tree(self):
        records = [record(1, 0), record(2, 0, condition=5, date=1700000000000), record(3, 10, taxon=200),
                   record(4, 20, taxon=25), record(5, 30, condition=4)]
        trees, metrics = build(records, [osm(2, 10)])
        self.assertEqual(set(trees), {"vilnius-tree-2", "vilnius-tree-5"})
        self.assertLess(trees["vilnius-tree-2"]["properties"]["height_m"], 1)
        self.assertEqual(trees["vilnius-tree-2"]["properties"]["evidence"]["height"], "Estimated")
        self.assertEqual(trees["vilnius-tree-5"]["properties"]["form"], "dead")
        self.assertEqual((metrics["coLocatedRecords"], metrics["removedTrees"], metrics["nonTreeOrUnclassified"]),
                         (1, 1, 1))

    def test_legacy_and_conflict_geometry(self):
        inside = osm(2, 10)
        inside["geometry"]["coordinates"] = coordinate(10, 10)
        trees, metrics = build(mapped=[osm(1, 0, leaf_type="needleleaved", circumference="1"), inside],
                              buildings=[{"geometry": polygon(5, 15)}])
        self.assertEqual(metrics["footprintOrWaterConflicts"], 1)
        self.assertNotIn(inside["id"], trees)
        p = trees["osm-node-1-tree-0"]["properties"]
        self.assertEqual((p["form"], p["species"], p["evidence"]["trunk"]), ("conifer", None, "Derived"))
        self.assertEqual(p["trunk_diameter_m"], .318)
        self.assertEqual(metrics["knownSpecies"], 0)

    def test_repeatable_forest_positions_respect_holes_and_observed_components(self):
        covers = [{"id": "wood", "properties": {"cover": "woodland"}, "geometry": polygon(0, 40, True)},
                  {"id": "yard", "properties": {"cover": "lawn"}, "geometry": polygon(-30, -10)}]
        trees, metrics = build(covers=covers)
        self.assertGreater(metrics["synthetic"], 0)
        self.assertEqual(trees, build(covers=covers)[0])
        for tree in trees.values():
            self.assertTrue(shape(covers[0]["geometry"]).contains(Point(tree["geometry"]["coordinates"])))
            self.assertEqual(tree["properties"]["evidence"]["position"], "Synthetic")
        # A real trunk inside the polygon suppresses fabricated individual positions.
        f = osm(1, 0)
        f["geometry"]["coordinates"] = coordinate(4, 4)
        self.assertEqual(build(mapped=[f], covers=covers)[1]["synthetic"], 0)
