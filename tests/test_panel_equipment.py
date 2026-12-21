# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from copy import deepcopy
from math import cos, radians

from shapely.affinity import affine_transform, rotate, translate
from shapely.geometry import Polygon, box, mapping

from scripts.panel_equipment import apply_equipment


def home(polygon, family="panel-relief", floors=5, origin_lat=54.7):
    """Project a fictional roof in metres into scene coordinates."""
    scale = 111320 * cos(radians(origin_lat))
    geometry = affine_transform(polygon, (1 / scale, 0, 0, 1 / 111132, 25.24, 54.73))
    fabric = dict(family=family, rule="vilnius-" + family, roof="flat", wall_color="#d4d0c8")
    return dict(id="sample", geometry=mapping(geometry),
                properties=dict(fabric=fabric, floors=floors, height_m=3 * floors))


class PanelEquipment(unittest.TestCase):
    def assert_layout(self, polygon, family="panel-relief", floors=5, origin_lat=54.7):
        source = home(polygon, family, floors, origin_lat)
        original = deepcopy(source)
        result = apply_equipment(source, origin_lat=origin_lat)
        self.assertEqual(source, original)
        self.assertIsNot(result, source)
        self.assertIs(apply_equipment(result, origin_lat=origin_lat), result)
        fabric = result["properties"]["fabric"]
        self.assertIn("Synthetic", fabric.pop("roof_fixture_method"))
        rows = fabric.pop("roof_fixtures")
        self.assertEqual(result, original)
        self.assertTrue(1 <= len(rows) <= 48)
        left, bottom, right, top = polygon.bounds
        bounds = translate(polygon, -(left + right) / 2, -(bottom + top) / 2)
        others = []
        for x, y, width, depth, angle in rows:
            self.assertTrue(.4 <= depth <= width <= 5)
            self.assertTrue(-90 <= angle < 90)
            item = rotate(box(x - width / 2, y - depth / 2, x + width / 2, y + depth / 2), angle)
            self.assertTrue(bounds.contains(item))
            self.assertGreaterEqual(bounds.boundary.distance(item), 1 - 1e-6)
            for other in others:
                self.assertGreaterEqual(item.distance(other), .9 - 1e-6)
            others.append(item)
        return rows

    def test_section_rhythm_is_specific_to_the_panel_family(self):
        for family, floors, length, width, expected in [
            ("panel-relief", 5, 32, 16, 16), ("panel-relief", 9, 23, 15, 9),
            ("panel-relief", 9, 69, 15, 27), ("panel-tower", 12, 23, 18, 9),
            ("panel-balcony", 5, 60, 12, 16), ("panel-loggia", 5, 72, 12, 24),
            ("panel-renovated", 5, 36, 12, 12),
        ]:
            with self.subTest(family=family, length=length):
                rows = self.assert_layout(box(0, 0, length, width), family, floors)
                self.assertEqual(len(rows), expected)

    def test_oblique_rows_keep_scene_scale_and_outer_box_origin(self):
        row = box(0, 0, 72, 12)
        bent = row.union(box(37, 10, 72, 21)).difference(box(37, -2, 73, 7))
        building = rotate(bent, 37, origin=(0, 0))
        rows = self.assert_layout(building, "panel-loggia", origin_lat=51)
        self.assertEqual(rows, self.assert_layout(Polygon(list(building.exterior.coords)[::-1]),
                                                 "panel-loggia", origin_lat=51))
        self.assertGreaterEqual(len(rows), 8)
        self.assertTrue(all(angle in (37, -53) for *_, angle in rows))

    def test_recesses_and_courtyard_boundaries_are_respected(self):
        outline = box(0, 0, 72, 24).difference(box(10, -1, 21, 14)).difference(box(30, 8, 54, 18))
        self.assert_layout(rotate(outline, -19), "panel-renovated")
        self.assert_layout(box(0, 0, 153, 12), "panel-loggia")

    def test_previous_reviews_and_competing_roof_data_take_precedence(self):
        for key in ("roof_fixtures", "roof_caps", "roof_fixture_reference", "roof_cap_reference",
                    "roof_colour_reference", "roof_fixture_method", "roof_finish", "roof_color"):
            with self.subTest(key=key):
                item = home(box(0, 0, 32, 16))
                item["properties"]["fabric"][key] = []
                self.assertIs(apply_equipment(item), item)
        for changes in (dict(architecture_target="model"), dict(roof_plan={}), dict(roof_shape="hipped"),
                        dict(height_m=7), dict(floors=True), dict(finish={"roof_material": "tile"})):
            item = home(box(0, 0, 32, 16))
            item["properties"].update(changes)
            self.assertIs(apply_equipment(item), item)
        for changes in (dict(rule="generic"), dict(roof="gable"), dict(review=True),
                        dict(facts={"wall": {"conflict": True}}), dict(facts={"roof": {"unread": True}})):
            item = home(box(0, 0, 32, 16))
            item["properties"]["fabric"].update(changes)
            self.assertIs(apply_equipment(item), item)

    def test_register_concrete_keeps_the_profile_note_when_adding_equipment(self):
        feature = home(box(0, 0, 46, 15), floors=9)
        concrete = dict(value="concrete", source="lt-ntr-register", status="Observed", unread=True)
        fabric = feature["properties"]["fabric"]
        fabric["facts"] = dict(finish=concrete)
        before = deepcopy(fabric["facts"])
        result = apply_equipment(feature)["properties"]["fabric"]
        self.assertIn("roof_fixtures", result)
        self.assertEqual(result["facts"], before)
        for facts in (dict(wall=concrete), dict(finish=dict(concrete, value="stone")),
                      dict(finish=dict(concrete, conflict=True)), dict(finish=concrete, roof={"unread": True})):
            with self.subTest(facts=facts):
                fabric["facts"] = facts
                self.assertIs(apply_equipment(feature), feature)

    def test_unknown_family_and_unsafe_outlines_are_unchanged(self):
        for feature in (home(box(0, 0, 35, 12), "timber"), home(box(0, 0, 48, 4)),
                        home(Polygon([(0, 0), (17, 15), (0, 15), (17, 0)])),
                        dict(home(box(0, 0, 35, 12)), geometry={"type": "Polygon", "coordinates": []})):
            self.assertIs(apply_equipment(feature), feature)
