# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the offline survey without downloading imagery."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import roof_survey as survey
from scripts.panel_city import generate_panels
from scripts.panel_roofs import validate_survey
from test_panel_series import WALL_PALETTES, home


class SurveyFixture:
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)
        self.feature = home()
        self.feature["properties"]["height_m"] = 16
        self.key = self.feature["id"]
        self.scene = dict(buildings=dict(features=[self.feature]), origin=[25.255, 54.7])
        self.features = survey.candidates(self.scene)
        self.tasks = survey.plan(self.features)

    def result(self):
        receipt = dict(service=survey.SERVICE, sha256="d"*64)
        rows = [[x, 0, 1.5, 1, 0] for x in (-6, -3, 0, 3, 6)]
        reading = dict(status="accepted", color="#77777a", fixtures=rows)
        with patch.object(survey, "load_export", return_value=(receipt, None)), \
                patch.object(survey, "pixel_outline"), patch.object(survey, "measure_roof", return_value=reading), \
                patch.object(survey, "measure_housings", return_value=[]):
            return survey.scan(self.features, self.tasks, self.cache, 54.7, fetch_limit=1)


class Survey(SurveyFixture, unittest.TestCase):
    def test_planner_groups_once_independent_of_order_and_retains_all_corners(self):
        other = home(center=(25.288, 54.7063))
        other["id"] = "nearby"
        far = home(center=(25.2, 54.686))
        far["id"] = "far"
        features = dict(self.features, nearby=other, far=far)
        tasks = survey.plan(features)
        self.assertEqual(tasks, survey.plan(dict(reversed(list(features.items())))))
        self.assertEqual([len(t["ids"]) for t in tasks], [2, 1])
        self.assertCountEqual([k for t in tasks for k in t["ids"]], features)
        self.assertTrue(all(1 <= t["size"] <= 3000 for t in tasks))
        self.assertGreater(tasks[0]["size"], 58/.2)
        self.scene["architecture"] = [dict(target=self.key)]
        self.assertFalse(survey.candidates(self.scene))

    def test_atlas_ownership_and_content_digest(self):
        raw = json.dumps(self.scene).encode()
        (self.cache / "detail.json").write_bytes(raw)
        entry = dict(scene="detail.json", sha256=sha256(raw).hexdigest())
        atlas = dict(kind="street-atlas", bbox=[25.02, 54.56, 25.49, 54.84], details=[entry])
        path = self.cache / "scene.json"
        path.write_text(json.dumps(atlas))
        found, lat = survey.read_scene(path)
        self.assertEqual(list(found), [self.key])
        self.assertAlmostEqual(lat, 54.7)
        atlas["details"].append(entry)
        path.write_text(json.dumps(atlas))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            survey.read_scene(path)
        (self.cache / "detail.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "checksum"):
            survey.read_scene(path)

    def test_offline_by_default_and_capped_on_export_failure(self):
        tasks = self.tasks + [dict(self.tasks[0], key="another", ids=[])]
        with patch.object(survey, "load_export", side_effect=OSError("test failure")) as request:
            cold = survey.scan(self.features, tasks, self.cache, 54.7)
            request.assert_not_called()
            self.assertEqual(cold["counts"]["missing"], 1)
            with patch("sys.stderr"):
                failed = survey.scan(self.features, tasks, self.cache, 54.7, fetch_limit=1)
            self.assertEqual(request.call_count, 1)
            self.assertTrue(request.call_args.kwargs["fetch"])
            self.assertEqual(failed["buildings"][self.key]["reason"], "Export failed")
            (self.cache / (tasks[0]["key"] + ".png")).touch()
            with self.assertRaises(OSError):
                survey.scan(self.features, tasks, self.cache, 54.7, fetch_limit=1)
            self.assertFalse(request.call_args.kwargs["fetch"])

    def test_receipt_and_wire_format_validation(self):
        with patch("sys.stderr"):
            report = self.result()
        validate_survey(report)
        for key, value in (("area", "wrong"), ("outline", None), ("status", "unknown"),
                           ("fixtures", [[0, 0, 1, 1, float("nan")]]), ("color", "#fff")):
            invalid = deepcopy(report)
            invalid["buildings"][self.key][key] = value
            with self.assertRaises(ValueError):
                validate_survey(invalid)
        report["exports"].clear()
        with self.assertRaises(ValueError):
            validate_survey(report)


@unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine")
class Integration(SurveyFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        with patch("sys.stderr"):
            self.report = self.result()
        self.row = self.report["buildings"][self.key]

    def render(self, report):
        scene = deepcopy(self.scene)
        totals = generate_panels(scene, survey=report)
        return totals, scene["buildings"]["features"][0]["properties"]["fabric"]

    def test_measured_layout_and_colour_have_separate_provenance(self):
        totals, fabric = self.render(self.report)
        self.assertEqual((totals["survey_roofs"], totals["survey_layouts"]), (1, 1))
        self.assertEqual(totals["reviewed_roofs"], 0)
        self.assertNotIn("roof_fixture_method", fabric)
        self.assertEqual(fabric["roof_fixtures"], self.row["fixtures"])
        self.assertEqual(fabric["roof_colour_reference"]["sha256"], "d"*64)
        self.assertNotIn("roof_color", fabric.get("synthetic_colours", []))
        self.assertEqual(fabric["facts"], self.scene["buildings"]["features"][0]["properties"]["fabric"]["facts"])
        estimated = self.render(None)[1]
        for rows in ([], self.row["fixtures"]*2, [[32, 0, 1, 1, 0]]):
            self.row["fixtures"] = rows
            totals, result = self.render(self.report)
            self.assertEqual(totals["survey_layouts"], 0)
            self.assertEqual(result["roof_fixtures"], estimated["roof_fixtures"])
            self.assertIn("roof_fixture_method", result)
            self.assertEqual(result["roof_color"], "#77777a")

    def test_stale_missing_or_rejected_measurements_do_not_change_the_build(self):
        baseline = self.render(None)
        for key, value in (("height_m", 15), ("year", 1965), ("outline", "a"*64),
                           ("floors", 9), ("status", "rejected"), ("status", "missing")):
            changed = deepcopy(self.report)
            changed["buildings"][self.key][key] = value
            self.assertEqual(self.render(changed), baseline)
        self.report["origin_lat"] = 54.72
        with self.assertRaisesRegex(ValueError, "origin"):
            self.render(self.report)

    def test_housings_need_room_on_the_measured_roof_and_preserve_the_fixture_layout(self):
        baseline = self.render(self.report)[1]
        self.row["housings"] = [[-18, 0, 7, 3, 0], [18, 0, 7, 3, 0]]
        totals, fabric = self.render(self.report)
        self.assertEqual(fabric["roof_housings"], self.row["housings"])
        self.assertEqual(fabric["roof_housing_reference"]["sha256"], "d"*64)
        self.assertEqual(fabric["roof_fixtures"], baseline["roof_fixtures"])
        self.assertEqual(totals["housing_roofs"], 1)
        self.assertEqual(totals["housings"], 2)
        for rows in ([[0, 0, 7, 3, 0]], [[28, 0, 7, 3, 0]],
                     [[-18, 0, 7, 3, 0], [-18, 1, 7, 3, 0]], [[-18, 5, 6, 3, 45]]):
            self.row["housings"] = rows
            self.assertEqual(self.render(self.report)[1], baseline)

    def test_lid_indices_refer_only_to_the_measured_layout(self):
        self.row["muted_lids"] = [0, 3]
        self.assertEqual(self.render(self.report)[1]["roof_muted_lids"], [0, 3])
        for indices in ([True], [1, 1], [4, 0], [5], [-1], [], None):
            self.row["muted_lids"] = indices
            with self.assertRaises(ValueError):
                validate_survey(self.report)
        self.row.update(fixtures=[], muted_lids=[0])
        with self.assertRaises(ValueError):
            validate_survey(self.report)

    def test_invalid_housings_are_rejected_before_rendering(self):
        for rows in ([[0, 0, 5, 1, 0]], [[0, 0, 3, 3, 0]], [[0, 0, 5, 3, float("inf")]],
                     [[0, 0, 13, 3, 0]], [[0, 0, 4, 5, 0]], [[0, 0, 6, 3, 0]] * 9, None):
            self.row["housings"] = rows
            with self.assertRaises(ValueError):
                validate_survey(self.report)

    def test_measured_housing_reserves_space_in_synthetic_layout(self):
        self.row.update(fixtures=[])
        baseline = self.render(self.report)[1]
        x, y = baseline["roof_fixtures"][0][:2]
        self.row["housings"] = [[x, y, 4, 2, 0]]
        totals, fabric = self.render(self.report)
        self.assertIn("roof_fixture_method", fabric)
        self.assertNotIn("roof_fixture_reference", fabric)
        self.assertEqual(fabric["roof_housings"], self.row["housings"])
        self.assertNotIn(baseline["roof_fixtures"][0], fabric["roof_fixtures"])
        self.assertEqual(totals["survey_layouts"], 0)

    def test_manual_review_and_existing_finishes_take_priority(self):
        with patch("scripts.panel_city.apply_roof", side_effect=lambda f, *args: f), \
                patch("scripts.panel_city.REVIEW") as review_file:
            review_file.read_bytes.return_value = json.dumps({"buildings": {self.key: {}}}).encode()
            self.assertEqual(self.render(self.report), self.render(None))
        self.scene["buildings"]["features"][0]["properties"]["finish"] = {"roof_color": "#aaaaaa"}
        self.assertEqual(self.render(self.report)[1], self.render(None)[1])
