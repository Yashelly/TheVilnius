# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from shapely.affinity import rotate
from shapely.geometry import Point, box

from scripts import panel_roofs as roofs


class PanelRoofs(unittest.TestCase):
    def setUp(self):
        geometry = dict(type="Polygon", coordinates=[[[0, 0], [1, 0], [1, 1], [0, 0]]])
        fabric = dict(family="panel-tower", roof="flat", rule="vilnius-panel-tower",
                      wall_color="#eeddbb", facts={"wall": {"value": "panel"}})
        self.feature = dict(id="test-block", geometry=geometry,
                            properties=dict(fabric=fabric, year_built=1990, height_m=32, floors=10,
                                            activity=dict(addresses=[dict(label="Sample 4")])))
        self.entry = dict(family="panel-tower", address="Sample 4", year=1990, floors=10,
                          outline=roofs.outline_id(geometry), color="#787e84")
        self.table = dict(buildings={"test-block": self.entry}, source=dict(name="Survey"))

    def test_only_changes_roof_paint_and_reference_once(self):
        original = deepcopy(self.feature)
        changed = roofs.apply_roof(self.feature, self.table)
        self.assertEqual(self.feature, original)
        self.assertIs(roofs.apply_roof(changed, self.table), changed)
        updated = changed["properties"]["fabric"]
        self.assertEqual(updated.pop("roof_color"), "#787e84")
        self.assertEqual(updated.pop("roof_colour_reference"), self.table["source"])
        self.assertEqual(changed, original)

    def test_preserves_existing_materials_plans_and_reviews(self):
        for props in (dict(architecture_target=True), dict(roof_plan={}), dict(roof_plan={"evidence": "manual"}),
                      dict(roof_shape="hipped"), dict(finish=dict(roof_material="metal")),
                      dict(finish=dict(roof_color="#abcdef"))):
            f = deepcopy(self.feature)
            f["properties"].update(props)
            self.assertIs(roofs.apply_roof(f, self.table), f)
        for changes in (dict(review=True), dict(roof_color="#abcdef"), dict(roof_finish="felt"),
                        dict(roof="gable"), dict(facts={"wall": {"conflict": True}}),
                        dict(facts={"renovated_year": {"value": 2026}})):
            f = deepcopy(self.feature)
            f["properties"]["fabric"].update(changes)
            self.assertIs(roofs.apply_roof(f, self.table), f)

    def test_requires_the_reviewed_building_and_an_unambiguous_address(self):
        for props in (dict(floors=9), dict(year_built=1991), dict(activity={}),
                      dict(activity={"addresses": [{"label": "Sample 4"}, {"label": "Other 2"}]})):
            f = deepcopy(self.feature)
            f["properties"].update(props)
            self.assertIs(roofs.apply_roof(f, self.table), f)
        for f in (dict(self.feature, id="other"), dict(self.feature, geometry={})):
            self.assertIs(roofs.apply_roof(f, self.table), f)
        self.entry["color"] = "blue"
        with self.assertRaises(ValueError):
            roofs.apply_roof(self.feature, self.table)

    def test_cli_is_read_only_by_default_and_respects_protected_models(self):
        with TemporaryDirectory() as work, redirect_stdout(StringIO()) as reports:
            source, output, table = [Path(work) / name for name in ("in.json", "out.json", "table.json")]
            protected = dict(self.feature, id="special")
            self.table["buildings"]["special"] = self.entry
            table.write_text(json.dumps(self.table), encoding="utf-8")
            scene = dict(buildings=dict(features=[self.feature, protected]), architecture=[dict(target="special")])
            source.write_text(json.dumps(scene), encoding="utf-8")
            with patch.object(roofs, "REVIEW", table):
                roofs.main([str(source)])
                self.assertEqual(json.loads(reports.getvalue())["id"], "test-block")
                self.assertFalse(output.exists())
                roofs.main([str(source), "--output", str(output)])
                self.assertEqual(json.loads(source.read_bytes()), scene)
                changed, saved = json.loads(output.read_bytes())["buildings"]["features"]
                self.assertEqual(saved, protected)
                self.assertEqual(changed["properties"]["fabric"]["roof_color"], "#787e84")
                with self.assertRaises(FileExistsError):
                    roofs.main([str(source), "--output", str(output)])

    def test_review_table_colours_reproduce_from_each_export(self):
        table = json.loads(roofs.REVIEW.read_bytes())
        self.assertEqual(table["licence"], "https://creativecommons.org/licenses/by/4.0/")
        self.assertTrue(table["buildings"])
        for entry in table["buildings"].values():
            bias = table["areas"][entry["area"]]["bias_rgb"]
            color = "#" + "".join(f"{a - b:02x}" for a, b in zip(entry["median_rgb"], bias, strict=True))
            self.assertEqual(entry["color"], color)
            self.assertRegex(color, r"^#[0-9a-f]{6}$")
            self.assertRegex(entry["outline"], r"^[0-9a-f]{64}$")

    def test_optional_layout_uses_the_same_roof_review_in_one_or_two_passes(self):
        self.entry.update(area="sample", offset_px=[4, -2])
        self.table["areas"] = {"sample": {"sha256": "export"}}
        layout = dict(self.entry, fixtures=[[0, 0, 1.4, 1, -45]])
        table = dict(buildings={"test-block": layout}, exports={"sample": "export"},
                     source=dict(name="Rooftop survey"))
        base = roofs.apply_roof(self.feature, self.table)
        self.assertNotIn("roof_fixtures", base["properties"]["fabric"])
        changed = roofs.apply_roof(base, self.table, table)
        self.assertEqual(changed, roofs.apply_roof(self.feature, self.table, table))
        self.assertIs(roofs.apply_roof(changed, self.table, table), changed)
        fabric = changed["properties"]["fabric"]
        self.assertEqual(fabric["roof_fixtures"], layout["fixtures"])
        self.assertEqual(fabric["roof_fixture_reference"], table["source"])
        for key, value in [("roof_fixture_reference", {}), ("roof_fixtures", []),
                           ("roof_color", "#000000"), ("roof_colour_reference", {}), ("review", True)]:
            protected = deepcopy(base)
            protected["properties"]["fabric"][key] = value
            self.assertIs(roofs.apply_roof(protected, self.table, table), protected)
        for field in ("address", "outline", "offset_px"):
            with patch.dict(layout, {field: "changed"}):
                self.assertIs(roofs.apply_roof(base, self.table, table), base)
        with patch.dict(table["exports"], sample="new survey"):
            self.assertIs(roofs.apply_roof(base, self.table, table), base)
        with patch.dict(layout, fixtures=[[1, 2, 1, 2, 0]]), self.assertRaises(ValueError):
            roofs.apply_roof(base, self.table, table)

    def test_fixture_table_is_bound_to_the_aligned_exports(self):
        review = json.loads(roofs.REVIEW.read_bytes())
        layouts = json.loads(roofs.FIXTURES.read_bytes())
        self.assertEqual(layouts["licence"], review["licence"])
        self.assertEqual(layouts["source"]["url"], review["source"]["url"])
        self.assertTrue(layouts["buildings"])
        for key, layout in layouts["buildings"].items():
            entry = review["buildings"][key]
            for field in ("address", "outline", "offset_px"):
                self.assertEqual(layout[field], entry[field])
            self.assertEqual(layouts["exports"][entry["area"]], review["areas"][entry["area"]]["sha256"])
            self.assertTrue(roofs.fixture_rows(layout["fixtures"]), key)

    def test_close_caps_remain_distinct_on_the_reviewed_roofs(self):
        layouts = json.loads(roofs.FIXTURES.read_bytes())
        for layout in layouts["buildings"].values():
            footprints = []
            for x, y, width, depth, angle in layout["fixtures"]:
                rect = rotate(box(x - width / 2, y - depth / 2, x + width / 2, y + depth / 2), angle)
                for other in footprints:
                    self.assertGreaterEqual(rect.distance(other), .75 - 1e-8, layout["address"])
                footprints.append(rect)
            for x, y, diameter in layout.get("caps", []):
                cap = Point(x, y).buffer(diameter / 2)
                for other in footprints:
                    self.assertGreaterEqual(cap.distance(other), .75, layout["address"])
                footprints.append(cap)

    def test_round_caps_can_upgrade_only_the_matching_layout_once(self):
        self.entry.update(area="sample", offset_px=[2, 1])
        self.table["areas"] = {"sample": {"sha256": "export"}}
        layout = dict(self.entry, fixtures=[[0, 0, 1.4, 1, -45]])
        layouts = dict(buildings={"test-block": layout}, exports={"sample": "export"},
                       source=dict(name="Top view"))
        base = roofs.apply_roof(self.feature, self.table, layouts)
        layout.update(caps=[[4, 3, .7]], cap_reference=dict(name="Side view", url="https://example.org/view"))
        changed = roofs.apply_roof(base, self.table, layouts)
        self.assertEqual(changed, roofs.apply_roof(self.feature, self.table, layouts))
        self.assertIs(roofs.apply_roof(changed, self.table, layouts), changed)
        after = deepcopy(changed)
        fabric = after["properties"]["fabric"]
        self.assertEqual(fabric.pop("roof_caps"), layout["caps"])
        self.assertEqual(fabric.pop("roof_cap_reference"), layout["cap_reference"])
        self.assertEqual(after, base)
        for field, value in (("roof_fixtures", []), ("roof_fixture_reference", {}),
                             ("roof_caps", []), ("roof_cap_reference", {})):
            protected = deepcopy(base)
            protected["properties"]["fabric"][field] = value
            self.assertIs(roofs.apply_roof(protected, self.table, layouts), protected)
        for overrides in (dict(caps=[]), dict(caps=[[0, 0, 1.1]]), dict(caps=[[0, False, .6]]),
                          dict(caps=[[0, 0, .6]] * 9), dict(cap_reference=None)):
            with patch.dict(layout, overrides), self.assertRaises(ValueError):
                roofs.apply_roof(base, self.table, layouts)

    def test_rejects_bad_rows_before_writing_a_scene(self):
        unit = [0, 0, 1.6, 1, 0]
        self.assertTrue(roofs.fixture_rows([unit] * 48))
        for rows in [None, [], [unit] * 49, [unit, None], [unit[:4]], [[0, 0, 1, .2, 0]],
                     [[0, 0, 6, 1, 0]], [[True, 0, 1, 1, 0]], [[0, float("nan"), 1, 1, 0]]]:
            self.assertFalse(roofs.fixture_rows(rows))
