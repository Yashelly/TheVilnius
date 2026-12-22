# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the combined panel generator on fictional full building records."""

import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from shapely.affinity import rotate
from shapely.geometry import box
from shapely.ops import unary_union

from scripts import panel_city
from scripts.panel_roofs import outline_id
from scripts.panel_series import classify
from test_panel_series import WALL_PALETTES, home, renovated


def later_plan():
    return unary_union([box(x * 5.5, y, (x + 1) * 5.5, y + 13.5)
                        for x, y in enumerate((0, 1, 2, 1, 0, 1, 2, 1))])


class RepeatedForms(unittest.TestCase):
    def test_short_returns_distinguish_later_rows_from_plain_slabs(self):
        for angle in (0, 43, 112):
            f = home(rotate(later_plan(), angle), year=1995, floors=9)
            found = classify(f)
            self.assertEqual(found["family"], "panel-relief")
            self.assertEqual(found["series"], "Later stepped row")
            self.assertNotIn("120V", found["label"])
        for f in (home(later_plan(), year=2001), home(later_plan(), year=1995, floors=12),
                  home(box(0, 0, 44, 16), year=1995), home(year=1992)):
            self.assertIsNone(classify(f))
        f = home(later_plan(), year=1994)
        f["properties"]["fabric"]["facts"]["floors"]["conflict"] = True
        self.assertIsNone(classify(f))

    def test_early_nine_storey_rows_need_two_short_offset_sections(self):
        plan = unary_union([box(0, 0, 18, 12.5), box(18, 3.5, 38, 16)])
        for angle in (0, 35, 122):
            found = classify(home(rotate(plan, angle), year=1966, floors=9))
            self.assertEqual((found["family"], found["series"]), ("panel-loggia", "Offset row"))
        self.assertIsNone(classify(home(plan, year=1966, floors=5)))
        self.assertIsNone(classify(home(box(0, 0, 38, 16), year=1966, floors=9)))

    def test_bent_sections_require_repeated_short_returns(self):
        offsets = (0, 1, 13, 14, 18, 17, 18, 17, 16, 15, 16, 15, 13, 12, 1, 0)
        plan = unary_union([box(i*5, y, (i+1)*5, y+14) for i, y in enumerate(offsets)])
        found = classify(home(plan, year=1984))
        self.assertEqual(found["series"], "Stepped wings")
        plain = unary_union([box(0, 0, 40, 14), box(40, 12, 80, 26)])
        self.assertIsNone(classify(home(plain, year=1984)))


@unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine")
class CityDetails(unittest.TestCase):
    def setUp(self):
        self.home = home()
        self.home["properties"].update(height_m=16, finish=None)
        self.scene = dict(buildings=dict(features=[self.home]), bbox=[25, 54.6, 25.5, 54.8],
                          metrics=dict(buildings=dict(fabric_families={"panel": 1}, fabric_basis={"structure": 1})))

    def test_reclassification_keeps_supplied_apartment_positions_visible(self):
        self.home["id"] = "building-osm-way-123"
        original = self.home["properties"]["fabric"]
        original.update(apartment_entrances=[[-12, -6], [12, -6]], entrance_basis=["Manual", "Manual"])
        panel_city.generate_panels(self.scene, entrances={self.home["id"]: []})
        updated = self.scene["buildings"]["features"][0]["properties"]["fabric"]
        self.assertEqual(updated["panel_entrances"], original["apartment_entrances"])
        self.assertNotIn("apartment_entrances", updated)
        self.assertEqual(updated["entrance_basis"], original["entrance_basis"])

    def test_project_entrances_after_classification_and_protect_models(self):
        self.home["id"] = key = "building-osm-way-123"
        a, b = self.home["geometry"]["coordinates"][0][:2]
        point = dict(node=1, lon=(a[0]+b[0])/2, lat=(a[1]+b[1])/2, kind="yes", flats=True, connected=False)
        self.assertEqual(panel_city.panel_ids(self.scene), {key})
        protected = dict(deepcopy(self.scene), architecture=[dict(target=key)])
        self.assertEqual(panel_city.generate_panels(protected, entrances={key: [point]}), {"matched": 0})
        report = panel_city.generate_panels(self.scene, entrances={key: [point]})
        self.assertEqual((report["entrance_buildings"], report["mapped_entrances"], report["estimated_entrances"]),
                         (1, 1, 0))
        fabric = self.scene["buildings"]["features"][0]["properties"]["fabric"]
        self.assertEqual(fabric["entrance_basis"], ["Mapped entrance with apartment ranges"])
        self.assertNotIn("panel_entrances", self.home["properties"]["fabric"])

    def test_all_steps_and_counts_are_repeatable_without_mutating_the_source(self):
        del self.home["properties"]["finish"]
        source = deepcopy(self.scene)
        report = panel_city.generate_panels(self.scene)
        self.assertEqual((report["matched"], report["generated_layouts"]), (1, 1))
        self.assertGreater(report["units"], 0)
        self.assertEqual(self.home, source["buildings"]["features"][0])
        fabric = self.scene["buildings"]["features"][0]["properties"]["fabric"]
        self.assertEqual(fabric["facts"], self.home["properties"]["fabric"]["facts"])
        self.assertEqual(fabric["synthetic_colours"], ["entrance_color", "roof_color"])
        self.assertNotIn("roof_fixture_reference", fabric)
        self.assertEqual(self.scene["metrics"]["buildings"]["fabric_families"], {"panel-balcony": 1})
        expected = deepcopy(self.scene)
        self.assertEqual(panel_city.generate_panels(self.scene), {"matched": 0})
        self.assertEqual(expected, self.scene)
        self.assertEqual(panel_city.generate_panels(source), report)
        self.assertEqual(expected, source)

    def test_protects_models_unknown_facts_and_conflicting_records(self):
        self.scene["architecture"] = [dict(target=self.home["id"])]
        unknown = dict(id="unmapped", properties=dict(fabric=dict(facts=dict(wall=None))))
        conflict = dict(renovated(), id="conflicting")
        conflict["properties"]["fabric"]["facts"]["wall"]["conflict"] = True
        self.scene["buildings"]["features"].extend([unknown, conflict])
        copy = deepcopy(self.scene)
        self.assertEqual(panel_city.generate_panels(self.scene), {"matched": 0})
        self.assertEqual(copy, self.scene)
        with self.assertRaisesRegex(ValueError, "untiled"):
            panel_city.generate_panels(dict(tiles=[]))

    def test_preserves_reviewed_layout_and_never_guesses_over_stale_alignment(self):
        self.home["properties"].pop("finish")
        row = dict(address="Apkasų g. 1000", family="panel-balcony", floors=5, year=1964,
                   outline=outline_id(self.home["geometry"]), color="#898a8b", area="test", offset_px=[0, 0])
        boxes = [[0, 0, 2, 1, 0]]
        layout = dict(row, fixtures=boxes)
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "fixtures").write_text(json.dumps(dict(source="Example", exports={"test": "abc"},
                buildings={self.home["id"]: layout})), encoding="utf-8")
            (path / "review").write_text(json.dumps(dict(source="Example", areas={"test": {"sha256": "abc"}},
                buildings={self.home["id"]: row})), encoding="utf-8")
            with patch.object(panel_city, "REVIEW", path / "review"), patch.object(panel_city, "FIXTURES", path / "fixtures"):
                moved = deepcopy(self.scene)
                moved["buildings"]["features"][0]["geometry"] = home(center=(25.29, 54.71))["geometry"]
                self.assertEqual(panel_city.generate_panels(self.scene)["reviewed_layouts"], 1)
                result = self.scene["buildings"]["features"][0]["properties"]["fabric"]
                self.assertEqual((result["roof_color"], result["roof_fixtures"]), ("#898a8b", boxes))
                self.assertNotIn("roof_fixture_method", result)
                self.assertEqual(panel_city.generate_panels(moved)["generated_layouts"], 0)
                self.assertNotIn("roof_fixtures", moved["buildings"]["features"][0]["properties"]["fabric"])

    def test_review_and_output_use_the_same_plan_and_never_overwrite_an_input(self):
        with TemporaryDirectory() as temp, redirect_stdout(StringIO()) as log:
            path = Path(temp) / "scene.json"
            path.write_text(json.dumps(self.scene), encoding="utf-8")
            panel_city.main([str(path)])
            result = path.with_name("preview.json")
            self.assertFalse(result.exists())
            panel_city.main([str(path), "--output", str(result)])
            a, b = log.getvalue().splitlines()
            self.assertEqual(a, b)
            self.assertEqual(json.loads(a)["matched"], 1)
            self.assertEqual(json.loads(result.read_bytes())["buildings"]["features"][0]["properties"]["fabric"]["family"],
                             "panel-balcony")
            with self.assertRaises(FileExistsError):
                panel_city.main([str(path), "--output", str(path)])
