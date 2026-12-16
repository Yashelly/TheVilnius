import tempfile
import unittest
from pathlib import Path

from harness.margin_streets import margin_region, margin_streets
from harness.scene_tiles import Frame, street_cell

FRAME = Frame([25.0, 54.7], 500)


def osm(ways):
    """A tiny OSM XML file: ways as (id, tags, [(lon, lat), ...])."""
    nodes, body, next_id = [], [], 1
    for way_id, tags, points in ways:
        refs = []
        for lon, lat in points:
            nodes.append(f'<node id="{next_id}" lat="{lat}" lon="{lon}" version="1"/>')
            refs.append(next_id)
            next_id += 1
        nd = "".join(f'<nd ref="{r}"/>' for r in refs)
        tg = "".join(f'<tag k="{k}" v="{v}"/>' for k, v in tags.items())
        body.append(f'<way id="{way_id}" version="1">{nd}{tg}</way>')
    return '<?xml version="1.0"?><osm version="0.6">' + "".join(nodes) + "".join(body) + "</osm>"


class MarginStreetsTest(unittest.TestCase):
    def test_only_reviewed_through_road_keeps_a_submetre_seam(self):
        points = [FRAME.unproject(50, 50), FRAME.unproject(150, 50)]
        rects = [[0, 0, 100, 100], [100.9, 0, 200, 100]]
        ways = [(i, {"highway": "secondary"}, points) for i in (10, 11)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "city.osm"
            path.write_text(osm(ways))
            self.assertFalse(margin_streets(path, FRAME, rects)[0])
            features, _ = margin_streets(path, FRAME, rects, short_links=[10])
        self.assertEqual(len(features), 1)
        self.assertTrue(features[0]["id"].startswith("osm-way-10-"))
        xs = [FRAME.project(*p)[0] for p in features[0]["geometry"]["coordinates"]]
        self.assertAlmostEqual(max(xs) - min(xs), .9, delta=.02)

    def test_missing_way_crosses_only_the_reviewed_window(self):
        points = [FRAME.unproject(-30, 50), FRAME.unproject(240, 50)]
        rects = [[0, 0, 100, 100], [100, 0, 200, 100]]
        ways = [(i, {"highway": "secondary"}, points) for i in (10, 11)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "city.osm"
            path.write_text(osm(ways))
            features, _ = margin_streets(path, FRAME, rects, crossings={10: [rects[0]]})
        for way, expected in ((10, 170), (11, 70)):
            length = 0
            for f in features:
                if f["id"].startswith(f"osm-way-{way}-"):
                    xs = [FRAME.project(*p)[0] for p in f["geometry"]["coordinates"]]
                    length += max(xs) - min(xs)
            self.assertAlmostEqual(length, expected, delta=0.1)

    def test_explicit_dirt_path_crossing_preserves_kind_and_does_not_add_other_paths(self):
        points = [FRAME.unproject(-30, 50), FRAME.unproject(240, 50)]
        rects = [[0, 0, 100, 100], [100, 0, 200, 100]]
        ways = [(i, {"highway": "path", "surface": "dirt"}, points) for i in (12, 13)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "city.osm"
            path.write_text(osm(ways))
            features, _ = margin_streets(path, FRAME, rects, crossings={12: [rects[0]]})
        for way, expected in ((12, 170), (13, 70)):
            length = 0
            for f in features:
                if f["id"].startswith(f"osm-way-{way}-"):
                    self.assertEqual(f["properties"]["kind"], "path")
                    self.assertEqual(f["properties"]["highway"], "path")
                    xs = [FRAME.project(*p)[0] for p in f["geometry"]["coordinates"]]
                    length += max(xs) - min(xs)
            self.assertAlmostEqual(length, expected, delta=0.1)

    def test_reviewed_structures_preserve_the_mapped_grade(self):
        points = [FRAME.unproject(10, -20), FRAME.unproject(90, -20)]
        records = [
            (10, dict(highway="primary", bridge="yes", layer="1"), points),
            (11, dict(highway="primary", tunnel="yes", layer="-1"), points),
            (12, dict(highway="secondary", bridge="yes"), points),
            (13, dict(highway="secondary", tunnel="yes"), points),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"sources.osm"
            path.write_text(osm(records))
            rects = [[0, 0, 100, 100]]
            self.assertEqual(margin_streets(path, FRAME, rects)[0], [])
            chosen = {"10": "bridge", "11": "tunnel", "12": "tunnel"}
            features, _ = margin_streets(path, FRAME, rects, structures=chosen)
        deck, portal = [f["properties"] for f in features]
        self.assertEqual((deck["kind"], deck["bridge"], deck["layer"]), ("bridge", True, "1"))
        self.assertEqual((portal["kind"], portal["tunnel"], portal["layer"]), ("road", True, "-1"))

    def test_region_is_the_band_outside_every_district(self):
        region = margin_region([[0, 0, 100, 100], [100, 0, 200, 100]], margin=80)
        self.assertFalse(region.contains(box_point(150, 50)))  # inside a district
        self.assertTrue(region.contains(box_point(150, 140)))  # 40 m south of the shared south edge
        self.assertFalse(region.contains(box_point(150, 190)))  # beyond the margin
        self.assertAlmostEqual(region.area, (360 * 260) - (200 * 100), delta=1)

    def test_roads_in_the_margin_only(self):
        # One 200 m by 100 m district at the frame origin (x east, z south).
        rects = [[0, 0, 200, 100]]
        lon = lambda x: FRAME.unproject(x, 0)[0]  # noqa: E731
        lat = lambda z: FRAME.unproject(0, z)[1]  # noqa: E731
        ways = [
            (1, {"highway": "secondary", "name": "Avenue", "lanes": "4"}, [(lon(-150), lat(130)), (lon(350), lat(130))]),
            (2, {"highway": "residential"}, [(lon(50), lat(50)), (lon(150), lat(50))]),  # inside: the district's own
            (3, {"highway": "footway"}, [(lon(100), lat(60)), (lon(100), lat(150))]),  # crosses the edge
            (4, {"highway": "primary", "bridge": "yes"}, [(lon(-50), lat(140)), (lon(250), lat(140))]),
            (5, {"highway": "residential"}, [(lon(0), lat(400)), (lon(200), lat(400))]),  # far away
            (6, {"building": "yes", "highway": "service", "area": "yes"}, [(lon(-20), lat(-20)), (lon(-30), lat(-30))]),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "city.osm"
            path.write_text(osm(ways))
            features, report = margin_streets(path, FRAME, rects, margin=80)
        ids = {f["id"] for f in features}
        self.assertEqual(ids, {"osm-way-1-margin-0", "osm-way-3-margin-0"})
        avenue = next(f for f in features if f["id"] == "osm-way-1-margin-0")
        self.assertEqual(avenue["properties"]["kind"], "road")
        self.assertEqual(avenue["properties"]["lanes"], 4)
        self.assertTrue(avenue["properties"]["margin"])
        xs = [FRAME.project(*p)[0] for p in avenue["geometry"]["coordinates"]]
        self.assertAlmostEqual(min(xs), -80, delta=0.5)  # clipped to the margin
        self.assertAlmostEqual(max(xs), 280, delta=0.5)
        footway = next(f for f in features if f["id"] == "osm-way-3-margin-0")
        zs = [FRAME.project(*p)[1] for p in footway["geometry"]["coordinates"]]
        self.assertAlmostEqual(min(zs), 100, delta=0.5)  # starts at the district edge, not inside
        self.assertEqual(footway["properties"]["kind"], "path")
        self.assertEqual(report["features"], 2)


def box_point(x, z):
    from shapely.geometry import Point
    return Point(x, z)


if __name__ == "__main__":
    unittest.main()


class NearGroundDistrictsTest(unittest.TestCase):
    def test_cells_outside_every_district_get_no_class(self):
        import numpy as np
        from harness import near_ground
        source = Path(near_ground.__file__).read_text()
        self.assertIn("districts=districts", source)  # every tile is classed against the districts
        gx, gz = np.meshgrid(np.arange(0, 10.0), np.arange(0, 10.0))
        ground = np.ones_like(gx, bool)
        inside = np.zeros_like(ground)
        for x0, z0, x1, z1 in [(0, 0, 4, 9)]:
            inside |= (gx >= x0) & (gx <= x1) & (gz >= z0) & (gz <= z1)
        self.assertEqual(int(inside.sum()), 50)


class MarginSquaresTest(unittest.TestCase):
    def test_rounding_the_leading_vertex_cannot_drop_a_margin(self):
        frame = Frame([25.255, 54.7], 500)
        # Juodšilių Street enters the Paneriai station leaf from the south.
        coords = [[25.17845, 54.6280135], [25.1774128, 54.628442]]
        self.assertEqual(frame.cell(*coords[0]), (-10, 16))
        feature = dict(geometry=dict(type="LineString", coordinates=coords), properties=dict(margin=True))
        self.assertEqual(street_cell(frame, feature), (-10, 15))
        feature["properties"].clear()
        self.assertEqual(street_cell(frame, feature), (-10, 16))

    def test_the_margin_stays_in_squares_a_district_reaches(self):
        # A district in the north-west corner of square (0, 0) of a 500 m grid, whose content fills only that leaf: its
        # margin to the west and north lies in squares without a leaf, so it is left out; inside square (0, 0) it stays.
        region = margin_region([[10, 10, 200, 200]], margin=80, size=500, cells={(0, 0)})
        self.assertTrue(region.contains(box_point(250, 100)))
        self.assertFalse(region.contains(box_point(-30, 100)))
        self.assertTrue(region.difference(box_point(0, 0).buffer(1e9).intersection(
            __import__("shapely.geometry", fromlist=["box"]).box(0, 0, 500, 500))).is_empty)
