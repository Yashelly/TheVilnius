# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from pyproj import Transformer
from shapely import transform
from shapely.affinity import rotate, translate
from shapely.geometry import Polygon, box, mapping

from scripts.panel_series import apply_series, classify, main


if find_spec("harness.city_classify"):
    from harness.city_classify import WALL_PALETTES
else:
    WALL_PALETTES = {}


def home(footprint=None, *, year=1964, floors=5, street="Apkasų", center=(25.288, 54.706)):
    """Fictional building in a study window. The supplied outline is in metres."""
    project = Transformer.from_crs(4326, 3346, always_xy=True)
    inverse = Transformer.from_crs(3346, 4326, always_xy=True)
    footprint = box(0, 0, 58, 12) if footprint is None else footprint
    geometry = transform(translate(footprint, *project.transform(*center)), inverse.transform, interleaved=False)
    facts = {key: dict(value=value, status="Observed", source="lt-ntr-register")
             for key, value in dict(year_built=year, floors=floors, wall="panel").items()}
    activity = dict(use="residential", addresses=[dict(label=f"{street} g. 1000")],
                    registeredPurposes=[dict(code=140)])
    fabric = dict(family="panel", roof="flat", rule="wall-panel", evidence="Observed", basis="structure",
                  facts=facts, use=dict(value="residential"))
    props = dict(building_type="apartments", year_built=year, year_built_status="Observed",
                 floors=floors, fabric=fabric, activity=activity)
    return dict(type="Feature", id="test-panel-block", geometry=mapping(geometry), properties=props)


LAZDYNAI = dict(street="Architektų", center=(25.210, 54.676), year=1970)
JUSTINISKES = dict(street="Taikos", center=(25.220, 54.716), year=1984)
STEPPED = Polygon([(0, 0), (5, 0), (5, 2), (10, 2), (10, 0), (15, 0), (15, 2), (19, 2),
                   (19, 0), (23, 0), (23, 15), (16, 15), (16, 13), (11, 13), (11, 15), (0, 15)])
TOWER = Polygon([(0, 0), (8, 0), (8, 2), (15, 2), (15, 0), (23, 0), (23, 6), (20, 6), (20, 12),
                 (23, 12), (23, 18), (15, 18), (15, 16), (8, 16), (8, 18), (0, 18), (0, 12),
                 (3, 12), (3, 6), (0, 6)])


def renovated():
    feature = home()
    fabric = feature["properties"]["fabric"]
    fabric.update(family="rendered", rule="register-renovated-block", evidence="Estimated",
                  variant="renovated-apartment-block", wall_color="#d2c2b9")
    fabric["facts"].update(renovated=dict(source="lt-ntr-register", value=True, status="Estimated"),
                           renovated_year=dict(source="lt-ntr-register", value=2012, status="Estimated"),
                           finish=dict(source="lt-ntr-register", value="plaster", status="Observed"))
    return feature


class PanelSeries(unittest.TestCase):
    def test_recognises_three_families_independent_of_orientation(self):
        wings = Polygon([(0, 11), (37, 0), (74, 11), (74, 23), (37, 12), (0, 23)])
        cases = [
            (box(0, 0, 58, 12), {}, "1-464A", "panel-balcony"),
            (box(0, 0, 93, 12), {}, "1-464A", "panel-balcony"),
            (box(0, 0, 120, 12), {}, "1-464A", "panel-balcony"),
            (wings, LAZDYNAI, "1-464LI", "panel-loggia"),
            (box(0, 0, 70, 13), dict(LAZDYNAI, floors=9), "1-464LI", "panel-loggia"),
            (STEPPED, JUSTINISKES, "120V", "panel-relief"),
        ]
        for footprint, params, series, family in cases:
            with self.subTest(series=series, params=params):
                feature = home(rotate(footprint, 34), **params)
                before = deepcopy(feature)
                choice = classify(feature)
                self.assertEqual(choice["series"], series)
                self.assertEqual(choice["family"], family)
                self.assertIn("estimated", choice["label"])
                self.assertIn(str(feature["properties"]["year_built"]), choice["reason"])
                self.assertEqual(feature, before)

    def test_age_or_location_alone_cannot_decide(self):
        for feature in (
            home(year=1962), home(floors=9), home(year=1970), home(center=(24.0, 55.0)),
            home(box(0, 0, 77, 12)), home(box(0, 0, 58, 20)),
            home(box(0, 0, 39, 12), floors=12, **LAZDYNAI),
            home(box(0, 0, 23, 15), **JUSTINISKES),
            home(STEPPED, **dict(JUSTINISKES, year=1977)),
        ):
            self.assertIsNone(classify(feature))

    def test_address_is_supporting_evidence_only(self):
        self.assertEqual(classify(home(year=1968))["score"], 10)
        for addresses in ([], [dict(label="Other g. 1")], [dict(label="Apkasų g. 1"), dict(label="Taikos g. 2")]):
            feature = home()
            feature["properties"]["activity"]["addresses"] = addresses
            match = classify(feature)
            self.assertEqual((match["score"], match["district"]), (9, "Vilnius"))
        match = classify(home(STEPPED, year=1980, center=(25.26, 54.69)))
        self.assertEqual((match["series"], match["score"]), ("120V", 8))
        # A transitional date and a marginal slab depth together need corroboration.
        self.assertIsNone(classify(home(box(0, 0, 71, 15), year=1979)))
        self.assertEqual(classify(home(box(0, 0, 71, 15), **dict(LAZDYNAI, year=1979)))["score"], 8)

    def test_tower_form_needs_a_compact_plan_and_no_series_number(self):
        for footprint, floors, year in ((TOWER, 10, 1991), (box(0, 0, 23, 16), 12, 1973)):
            match = classify(home(rotate(footprint, 35), year=year, floors=floors))
            self.assertEqual((match["series"], match["family"]), ("Tower", "panel-tower"))
            self.assertNotIn("series", match["label"])
        for footprint, floors, year in ((box(0, 0, 70, 13), 10, 1970), (box(0, 0, 23, 18), 10, 1990),
                                       (TOWER, 10, 1970), (TOWER, 12, 1975)):
            self.assertIsNone(classify(home(footprint, year=year, floors=floors)))

    def test_renovation_requires_a_positive_register_flag_and_compatible_finish(self):
        for key, change in (("renovated", dict(value=False)), ("renovated", dict(value=1)),
                            ("renovated", dict(source="unknown")), ("renovated_year", dict(value=1963)),
                            ("finish", dict(value="stone")), ("renovated_year", dict(conflict=True))):
            feature = renovated()
            feature["properties"]["fabric"]["facts"][key].update(change)
            self.assertIsNone(classify(feature))
        feature = renovated()
        del feature["properties"]["fabric"]["facts"]["renovated_year"]
        self.assertEqual(classify(feature)["series"], "Renovated")
        feature["properties"]["finish"] = dict(wall_color="#882233")
        self.assertIsNone(classify(feature))

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_keeps_the_existing_paint_and_renovation_evidence(self):
        feature = renovated()
        match = classify(feature)
        fabric = apply_series(feature, match)["properties"]["fabric"]
        self.assertEqual(fabric["family"], "panel-renovated")
        self.assertEqual(fabric["wall_color"], "#d2c2b9")
        self.assertEqual(fabric["facts"], feature["properties"]["fabric"]["facts"])
        self.assertEqual(fabric["evidence"], "Estimated")

    def test_protects_unverified_and_conflicting_records(self):
        for key in ("year_built", "floors", "wall"):
            for change in (None, dict(source="unknown"), dict(status="Estimated"), dict(conflict={"scene": 7}),
                           dict(unread=True), dict(value=0)):
                feature = home()
                facts = feature["properties"]["fabric"]["facts"]
                if change is None:
                    del facts[key]
                else:
                    facts[key].update(change)
                self.assertIsNone(classify(feature))

    def test_keeps_renovations_and_special_finishes(self):
        for key, value in (("renovated", True), ("renovated_year", 2012), ("finish", "plaster")):
            feature = home()
            feature["properties"]["fabric"]["facts"][key] = dict(value=value, status="Observed")
            self.assertIsNone(classify(feature))
        for change in (dict(roof_shape="gabled"), dict(roof_plan={"runs": []}), dict(year_built_status="Estimated"),
                       dict(finish={"wall_color": "red"}), dict(building_type="school"), dict(renovation_year=2018)):
            feature = home()
            feature["properties"].update(change)
            self.assertIsNone(classify(feature))
        for change in (dict(family="rendered"), dict(use={"value": "service"}), dict(review=True),
                       dict(roof="hipped"), dict(wall_color="#abcdef"), dict(variant="reviewed")):
            feature = home()
            feature["properties"]["fabric"].update(change)
            self.assertIsNone(classify(feature))

    def test_requires_unambiguous_residential_use_and_valid_polygon(self):
        for change in (dict(use="mixed"), dict(registeredPurposes=[dict(code=140)] * 2),
                       dict(registeredPurposes=[dict(code=210)]), dict(condition="renovated")):
            feature = home()
            feature["properties"]["activity"].update(change)
            self.assertIsNone(classify(feature))
        for geometry in (None, dict(type="Point", coordinates=[25.288, 54.706]), dict(type="Polygon", coordinates=[]),
                         mapping(Polygon([(0, 0), (2, 1), (2, 0), (0, 1)])),
                         home(box(0, 0, 58, 12).difference(box(1, 1, 4, 4)))["geometry"]):
            self.assertIsNone(classify(dict(home(), geometry=geometry)))

    def test_shop_in_an_apartment_block_does_not_veto_the_residential_facade(self):
        feature = home()
        activity = feature["properties"]["activity"]
        activity.update(use="mixed", mappedType="apartments", premises=[{"category": "shop"}],
                        useEvidence="Derived from residential classification and mapped premises")
        self.assertEqual(classify(feature)["series"], "1-464A")
        for change in (dict(premises=[]), dict(mappedType="commercial"), dict(useEvidence="Unknown"),
                       dict(registeredPurposes=[dict(code=140), dict(code=210)])):
            other = deepcopy(feature)
            other["properties"]["activity"].update(change)
            self.assertIsNone(classify(other))

    def test_generic_mapped_building_needs_a_unique_register_match(self):
        feature = home()
        feature["properties"]["building_type"] = "yes"
        activity = feature["properties"]["activity"]
        activity.update(mappedType="yes")
        self.assertIsNone(classify(feature))
        activity.update(useEvidence="Derived from registered purpose and unique footprint containment")
        self.assertEqual(classify(feature)["series"], "1-464A")
        activity["registeredPurposes"] = [dict(code=210)]
        self.assertIsNone(classify(feature))

    def test_untyped_cadastre_outline_needs_a_unique_register_match(self):
        feature = renovated()
        del feature["properties"]["building_type"]
        activity = feature["properties"]["activity"]
        self.assertIsNone(classify(feature))
        activity.update(useEvidence="Derived from registered purpose and unique footprint containment")
        self.assertEqual(classify(feature)["series"], "Renovated")
        activity.update(mappedType="commercial")
        self.assertIsNone(classify(feature))

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_neighbouring_sections_share_a_concrete_tone(self):
        colors = set()
        for i in range(10):
            feature = dict(home(STEPPED, **JUSTINISKES), id=f"section-{i}")
            match = classify(feature)
            colors.add(apply_series(feature, match)["properties"]["fabric"]["wall_color"])
        self.assertEqual(len(colors), 1)

    def test_does_not_apply_stale_classification(self):
        feature = home()
        match = classify(feature)
        feature["properties"]["fabric"]["facts"]["renovated"] = dict(value=True)
        with self.assertRaises(ValueError):
            apply_series(feature, match)
        self.assertIs(apply_series(feature, None), feature)

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_can_apply_without_changing_original_facts_or_neighbouring_fields(self):
        for feature in (home(), home(box(0, 0, 39, 12), **LAZDYNAI), home(STEPPED, **JUSTINISKES)):
            before = deepcopy(feature)
            match = classify(feature)
            result = apply_series(feature, match)
            self.assertEqual(apply_series(feature, match), result)
            self.assertEqual(feature, before)
            fabric = result["properties"]["fabric"]
            self.assertIn(fabric["wall_color"], WALL_PALETTES[match["family"]])
            self.assertEqual(fabric["evidence"], "Estimated")
            self.assertEqual(fabric["facts"], feature["properties"]["fabric"]["facts"])
            self.assertEqual(fabric["roof"], "flat")
            self.assertNotIn("basis", fabric)
            self.assertEqual(dict(result["properties"], fabric=feature["properties"]["fabric"]), feature["properties"])
            self.assertIsNone(classify(result))

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_scene_command_previews_by_default_and_respects_reviewed_models(self):
        with TemporaryDirectory() as work, redirect_stdout(StringIO()) as reports:
            source, output = Path(work) / "in.json", Path(work) / "out.json"
            scene = dict(buildings=dict(features=[home(), dict(home(), id="model")]),
                         architecture=[dict(target="model")])
            source.write_text(json.dumps(scene), encoding="utf-8")
            before = source.read_bytes()
            main([str(source)])
            self.assertEqual(json.loads(reports.getvalue())["id"], "test-panel-block")
            self.assertFalse(output.exists())
            main([str(source), "--output", str(output)])
            changed, model = json.loads(output.read_bytes())["buildings"]["features"]
            self.assertEqual(changed["properties"]["fabric"]["family"], "panel-balcony")
            self.assertEqual(model, json.loads(before)["buildings"]["features"][1])
            with self.assertRaises(FileExistsError):
                main([str(source), "--output", str(source)])
            self.assertEqual(source.read_bytes(), before)
