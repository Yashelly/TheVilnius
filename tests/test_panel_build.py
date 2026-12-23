# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the Vilnius adapter with the ordinary engine pin and the optional panel generator."""

import json
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = find_spec("harness.cli")


@unittest.skipUnless(find_spec("fcntl") and ADAPTER and Path(ADAPTER.origin) == ROOT / "harness/cli.py",
                     "Requires the linked Vilnius build adapter on a POSIX host")
class PanelBuild(unittest.TestCase):
    def test_external_atlas_rebuild_changes_the_massing_cache_dependency(self):
        from harness import stages

        with TemporaryDirectory() as folder:
            path = Path(folder) / "scene.json"
            args = Namespace(atlas_manifest=path)
            path.write_text('{"details":[]}', encoding="utf-8")
            original = stages._arg_value(args, "atlas_manifest")
            path.write_text('{"details":[{"sha256":"updated"}]}', encoding="utf-8")
            self.assertNotEqual(stages._arg_value(args, "atlas_manifest"), original)

    def test_panel_paint_is_averaged_for_massing_but_roof_colour_is_retained(self):
        from harness import city_massing
        from harness.city_classify import WALL_PALETTES, far_tone, rgb

        if "panel-relief" not in WALL_PALETTES:
            self.skipTest("Requires the paired engine")
        fabric = dict(family="panel-relief", roof="flat", wall_color="#c3c2bd", roof_color="#82868b",
                      context="housing")
        record = dict(id="sample", detail="area", props=dict(fabric=fabric))
        state = dict(_buildings=[record])
        rules = dict(roof_tone={}, facade_tone=dict(factor=1))
        with patch.object(city_massing, "rules", return_value=rules):
            city_massing.classify(None, state, None)
        result = state["_classes"][0]
        self.assertEqual(result["wall_rgb"], rgb(far_tone(fabric["wall_color"]), 1))
        self.assertEqual(result["roof_rgb"], rgb(fabric["roof_color"], 1))

    def test_build_only_uses_the_generator_on_request_and_hashes_the_result(self):
        from harness import cli
        from harness.area_pipeline import AREA
        from harness.context import digest
        from scripts import panel_city

        def stages(context, state, args, store):
            state.update(buildings=dict(features=[]), geography=dict(features=[]))
            return []

        def generate(scene):
            scene["buildings"]["features"].append(dict(id="example"))
            return dict(matched=1)

        config = dict(id="sample", title="Example", bbox=[1, 2, 3, 4])
        context = Namespace(cache="unused", records={})
        with (TemporaryDirectory() as output, redirect_stdout(StringIO()),
              patch.object(cli, "area", return_value=config), patch.object(cli, "BuildContext", return_value=context),
              patch.object(AREA, "run", side_effect=stages),
              patch.object(panel_city, "require_panel_engine") as require,
              patch.object(panel_city, "generate_panels", side_effect=generate) as generator):
            args = Namespace(config="sample", cache="unused", offline=True, no_stage_cache=True, output=output)
            path = Path(output) / "sample"
            cli.build(args)
            generator.assert_not_called()
            require.assert_not_called()
            self.assertNotIn("panel_details", json.loads((path / "sources.json").read_bytes()))
            args.panel_details = True
            cli.build(args)
            generator.assert_called_once()
            scene = path / "scene.json"
            self.assertEqual(json.loads(scene.read_bytes())["buildings"]["features"], [dict(id="example")])
            receipt = json.loads((path / "sources.json").read_bytes())
            self.assertEqual(receipt["scene_sha256"], digest(scene))
            self.assertEqual(receipt["panel_details"], dict(matched=1))
            require.side_effect = ValueError("Incompatible engine")
            with self.assertRaisesRegex(ValueError, "Incompatible engine"):
                cli.build(args)
            self.assertEqual(receipt["scene_sha256"], digest(scene))

    def test_build_rejects_bad_survey_options_before_loading_inputs(self):
        from harness import cli

        with TemporaryDirectory() as output, patch.object(cli, "area") as area:
            path = Path(output) / "survey.json"
            args = Namespace(config="sample", panel_details=False, roof_survey=path)
            with self.assertRaisesRegex(ValueError, "--roof-survey requires --panel-details"):
                cli.build(args)
            args.panel_details = True
            with self.assertRaisesRegex(ValueError, "Invalid --roof-survey file"):
                cli.build(args)
            path.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid --roof-survey file"):
                cli.build(args)
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "--roof-survey.*ORT10LT"):
                cli.build(args)
            area.assert_not_called()

    def test_district_entrances_are_read_after_stages_and_recorded_in_the_receipt(self):
        from harness import cli
        from harness.area_pipeline import AREA
        from harness.context import digest
        from scripts import panel_city

        key = "building-osm-way-123"
        def stages(context, state, args, store):
            feature = dict(id=key, properties=dict(fabric=dict(facts=dict(wall=dict(value="panel")))))
            state.update(buildings=dict(features=[feature]), geography=dict(features=[]))
            return []

        config = dict(id="sample", title="Example", bbox=[1, 2, 3, 4])
        context = Namespace(cache="unused", records={})
        with (TemporaryDirectory() as output, redirect_stdout(StringIO()),
              patch.object(cli, "area", return_value=config), patch.object(cli, "BuildContext", return_value=context),
              patch.object(AREA, "run", side_effect=stages),
              patch.object(panel_city, "require_panel_engine"),
              patch.object(panel_city, "read_entrances", return_value={key: []}) as reader,
              patch.object(panel_city, "read_walk_obstacles", return_value="regional index") as obstacles,
              patch.object(panel_city, "generate_panels", return_value=dict(matched=0)) as generator):
            path = Path(output) / "district.osm"
            args = Namespace(config="sample", cache="unused", offline=True, no_stage_cache=True,
                             output=output, entrance_osm=path)
            with self.assertRaisesRegex(ValueError, "--entrance-osm requires"):
                cli.build(args)
            args.panel_details = True
            with self.assertRaisesRegex(ValueError, "Missing --entrance-osm"):
                cli.build(args)
            path.write_text("<osm/>", encoding="utf-8")
            cli.build(args)
            reader.assert_called_once_with(path, {key}, verified_only=True)
            obstacles.assert_called_once_with(path)
            self.assertEqual(generator.call_args.kwargs, {"entrances": {key: []}, "walk_obstacles": "regional index"})
            receipt = json.loads((Path(output) / "sample" / "sources.json").read_bytes())
            self.assertEqual(receipt["panel_details"]["entrance_osm_sha256"], digest(path))
            config["kind"] = "municipal_streets"
            with self.assertRaisesRegex(ValueError, "inventory OSM"):
                cli.build(args)

    def test_build_cli_passes_parsed_survey_to_district_and_atlas(self):
        from harness import cli, street_atlas
        from harness.area_pipeline import AREA
        from scripts import panel_city, panel_roofs

        def stages(context, state, args, store):
            state.update(buildings=dict(features=[]), geography=dict(features=[]))
            return []

        config = dict(id="sample", title="Example", bbox=[1, 2, 3, 4])
        context = Namespace(cache="unused", records={}, config=config)
        survey = dict(schema=1, source=panel_roofs.SOURCE, credit=panel_roofs.CREDIT,
                      licence=panel_roofs.LICENCE, service=panel_roofs.SERVICE, origin_lat=54.7,
                      buildings={"sample-block": dict(status="missing")}, exports={})
        with (TemporaryDirectory() as output, redirect_stdout(StringIO()),
              patch.object(cli, "area", return_value=config), patch.object(cli, "BuildContext", return_value=context),
              patch.object(AREA, "run", side_effect=stages), patch.object(panel_city, "require_panel_engine"),
              patch.object(panel_roofs, "validate_survey", wraps=panel_roofs.validate_survey) as validate,
              patch.object(panel_city, "generate_panels", return_value=dict(matched=0)) as generate,
              patch.object(street_atlas, "_build_atlas") as atlas):
            path = Path(output) / "survey.json"
            path.write_text(json.dumps(survey), encoding="utf-8")
            argv = ["city", "build", "sample", "--panel-details", "--roof-survey", str(path),
                    "--output", output, "--no-stage-cache", "--offline"]
            with patch("sys.argv", argv):
                cli.main()
                validate.assert_called_once_with(survey)
                generate.assert_called_once()
                self.assertEqual(generate.call_args.kwargs, {"survey": survey})
                atlas.assert_not_called()
                config["kind"] = "municipal_streets"
                validate.reset_mock()
                cli.main()
                validate.assert_called_once_with(survey)
                atlas.assert_called_once()
                self.assertEqual(atlas.call_args.kwargs, {"survey": survey})
                generate.assert_called_once()

    def test_only_the_five_panel_families_move_details_to_render_tiles(self):
        from harness import scene_tiles as tiles

        details = dict(wall_color="#abcdef", roof_color="#888888", wall_finish="plaster", chimney=False,
                       gable_color="#999999", balcony_color="#aaaaaa", entrance_color="#454545",
                       roof_finish="felt", storey_m=2.8, roof_fixtures=[[0, 0, 2, 1, 45]], roof_caps=[[3, 0, 0.6]],
                       roof_housings=[[-10, 0, 7, 3, 0]], roof_muted_lids=[0], panel_entrances=[[1, -6]])
        metadata = dict(roof_cap_reference={"name": "Example"}, roof_housing_reference={"name": "Photo"},
                        roof_fixture_method="Estimated", entrance_basis=["Mapped staircase"],
                        entrance_reference=dict(name="Map", url="https://example.org"), facts={})
        families = ("panel-balcony", "panel-loggia", "panel-relief", "panel-renovated", "panel-tower")
        for family in (*families, "panel", "rendered"):
            with self.subTest(family=family):
                base = dict(family=family, roof="flat")
                feature = dict(id="block", properties=dict(fabric={**base, **details, **metadata}))
                render, rest = tiles.split_feature("buildings", feature)
                expected = {**base, **details} if family in families else base
                self.assertEqual(render["properties"]["fabric"], expected)
                self.assertEqual(tiles.merge_feature(render, rest), feature)

    def test_ordinary_entrances_reach_tiles_without_their_evidence(self):
        from harness import scene_tiles as tiles

        base = dict(family="brick", roof="gabled", apartment_entrances=[[-8, 6], [8, 6]],
                    entrance_walks=[[0, 0, 4, 2, 0, "path"]])
        fabric = dict(base, entrance_basis=["Estimated"] * 2, entrance_reference=dict(name="Map"),
                      entrance_walk_sources=["osm-way-101-path-0"], entrance_walk_basis="Estimated")
        feature = dict(id="block", properties=dict(fabric=fabric))
        render, rest = tiles.split_feature("buildings", feature)
        self.assertEqual(render["properties"]["fabric"], base)
        self.assertEqual(tiles.merge_feature(render, rest), feature)

    def test_roof_plans_suppress_derived_details_even_if_only_the_inspector_reads_them(self):
        from harness import scene_tiles as tiles

        for plan in (dict(evidence="Reviewed"), dict(color="#aaaaaa")):
            fabric = dict(family="panel-tower", roof="flat", roof_color="#eeeeee", roof_caps=[[3, 0, .6]],
                          roof_fixtures=[[0, 0, 2, 1, 45]], roof_housings=[[-10, 0, 7, 3, 0]],
                          roof_muted_lids=[0], wall_color="#ababab", panel_entrances=[[1, -6]])
            feature = dict(id="block", properties=dict(fabric=fabric, roof_plan=plan))
            render, rest = tiles.split_feature("buildings", feature)
            self.assertEqual(render["properties"]["fabric"],
                             dict(family="panel-tower", roof="flat", wall_color="#ababab", panel_entrances=[[1, -6]]))
            self.assertEqual(tiles.merge_feature(render, rest), feature)
