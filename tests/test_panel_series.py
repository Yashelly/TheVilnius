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
from shapely.ops import unary_union

from scripts.panel_series import apply_series, classify, main, review


if find_spec("harness.city_classify"):
    from harness.city_classify import WALL_PALETTES, seed_for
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


def offset_row(width, offsets):
    """Join 12 m deep sections along the street, offsetting each front wall."""
    return unary_union([box(i * width, y, (i + 1) * width, y + 12) for i, y in enumerate(offsets)])


def plastered():
    feature = home()
    fabric = feature["properties"]["fabric"]
    fabric.update(family="rendered", rule="register-rendered-block", evidence="Derived", basis="finish")
    fabric["facts"]["finish"] = dict(source="lt-ntr-register", value="plaster", status="Observed")
    return feature


def renovated():
    feature = home()
    fabric = feature["properties"]["fabric"]
    fabric.update(family="rendered", rule="register-renovated-block", evidence="Estimated",
                  variant="renovated-apartment-block", wall_color="#d2c2b9")
    fabric["facts"].update(renovated=dict(source="lt-ntr-register", value=True, status="Estimated"),
                           renovated_year=dict(source="lt-ntr-register", value=2012, status="Estimated"),
                           finish=dict(source="lt-ntr-register", value="plaster", status="Observed"))
    return feature


@unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine")
class RegisterStoreys(unittest.TestCase):
    def setUp(self):
        self.feature = home()
        props = self.feature["properties"]
        del props["floors"]
        self.source = "https://data.gov.lt/datasets/2838/?resource_version=1443"
        props["activity"]["registeredPurposes"][0].update(source=self.source, record="example")
        props.update(footprint_area_m2=696, height_status="Synthetic", height_source="District massing rules",
                     height_m=12.8, height_method="Large-footprint massing rule")

    def test_only_uses_the_register_when_requested_and_keeps_facts(self):
        before = deepcopy(self.feature)
        self.assertEqual(review(self.feature), (self.feature, None))
        candidate, match = review(self.feature, register_storeys=True)
        result = apply_series(candidate, match)["properties"]
        self.assertEqual(result["fabric"]["family"], "panel-balcony")
        self.assertEqual(result["fabric"]["facts"], before["properties"]["fabric"]["facts"])
        self.assertEqual((result["floors"], result["height_m"], result["height_status"]), (5, 16, "Estimated"))
        self.assertEqual(result["height_source"], self.source)
        self.assertEqual(result["floors_source"], self.source)
        self.assertEqual(self.feature, before)

    def test_protects_existing_heights_and_unmatched_buildings(self):
        for change in (dict(height_status="Observed"), dict(height_status="Derived"), dict(height_status="Estimated"),
                       dict(height_method="Custom guess"), dict(height_m=14), dict(height_source="Survey"),
                       dict(footprint_area_m2=None), dict(footprint_area_m2=300), dict(floors=4),
                       dict(floors_source="survey"), dict(roof_plan={"runs": []}), dict(architecture_target=True),
                       dict(year_built=1990), dict(activity={"registeredPurposes": []})):
            other = deepcopy(self.feature)
            other["properties"].update(change)
            with self.subTest(change=change):
                self.assertEqual(review(other, register_storeys=True), (other, None))
        unsupported = dict(self.feature, geometry=home(box(0, 0, 26, 26))["geometry"])
        self.assertEqual(review(unsupported, register_storeys=True), (unsupported, None))
        custom = deepcopy(self.feature)
        custom["properties"]["fabric"]["storey_m"] = 2.8
        self.assertEqual(review(custom, register_storeys=True), (custom, None))

    def test_rejects_uncertain_counts_and_ambiguous_register_records(self):
        for change in (dict(unread=True), dict(conflict={"scene": 3}), dict(status="Estimated"),
                       dict(source="unknown"), dict(value=5.0), dict(value=True), dict(value="5")):
            other = deepcopy(self.feature)
            other["properties"]["fabric"]["facts"]["floors"].update(change)
            self.assertEqual(review(other, register_storeys=True), (other, None))
        record = self.feature["properties"]["activity"]["registeredPurposes"][0]
        for uses in ([record, record], [dict(record, record=None)], [dict(record, source="elsewhere")]):
            other = deepcopy(self.feature)
            other["properties"]["activity"]["registeredPurposes"] = uses
            self.assertEqual(review(other, register_storeys=True), (other, None))

    def test_preview_and_saved_scene_agree_and_skip_landmarks(self):
        with TemporaryDirectory() as work, redirect_stdout(StringIO()) as reports:
            source, output = Path(work) / "in.json", Path(work) / "out.json"
            model = dict(self.feature, id="protected")
            scene = dict(buildings=dict(features=[self.feature, model]), architecture=[dict(target="protected")])
            source.write_text(json.dumps(scene), encoding="utf-8")
            main([str(source)])
            self.assertFalse(reports.getvalue())
            main([str(source), "--register-storeys", "--output", str(output)])
            report = json.loads(reports.getvalue())
            self.assertEqual((report["register_floors"], report["previous_height_m"]), (5, 12.8))
            changed, saved = json.loads(output.read_bytes())["buildings"]["features"]
            original, protected = json.loads(source.read_bytes())["buildings"]["features"]
            self.assertEqual(changed["properties"]["height_m"], report["estimated_height_m"])
            self.assertNotIn("floors", original["properties"])
            self.assertEqual(saved, protected)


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
            home(box(0, 0, 77, 12), year=1967), home(box(0, 0, 58, 20)),
            home(box(0, 0, 39, 12), floors=12, **LAZDYNAI),
            home(box(0, 0, 23, 15), **JUSTINISKES),
            home(STEPPED, **dict(JUSTINISKES, year=1977)),
        ):
            self.assertIsNone(classify(feature))

    def test_multi_section_plans(self):
        angled = Polygon([(0, 0), (74, 0), (106, 22.4), (99.1, 32.2), (70.2, 12), (0, 12)])
        split = Polygon([(0, 0), (35, 0), (35, 2), (74, 2), (106, 24.4), (99.1, 34.2),
                         (70.2, 14), (35, 14), (35, 12), (0, 12)])
        for outline, year, floors, series in (
            (offset_row(39, (0, 4)), 1970, 5, "1-464LI"),
            (offset_row(39, (0, 4, 0)), 1971, 5, "1-464LI"),
            (angled, 1972, 5, "1-464LI"),
            (split, 1970, 5, "1-464LI"),
            (offset_row(6, (0, 2, 8, 2, 8, 2, 6, 0)), 1981, 5, "120V"),
            (offset_row(6, (0, 4, 8, 4) * 4), 1986, 9, "120V"),
        ):
            with self.subTest(outline=outline, year=year, floors=floors):
                feature = home(rotate(outline, 34), year=year, floors=floors)
                self.assertEqual(classify(feature)["series"], series)

    def test_multi_section_plans_still_require_supported_dates_use_and_shape(self):
        stepped = offset_row(6, (0, 4, 8, 4) * 4)
        feature = home(stepped, year=1984)
        feature["properties"]["fabric"]["facts"]["finish"] = dict(value="stone", status="Observed")
        self.assertIsNone(classify(feature))
        for outline, year, floors in (
            (stepped, 1975, 5),
            (stepped, 1984, 12),
            (offset_row(39, (0, 4, 0)), 1970, 9),
            (offset_row(39, (0, 4, 0)), 1988, 5),
            (offset_row(24, (0, 4, 8, 4)), 1984, 5),
            (box(0, 0, 96, 16), 1984, 9),
        ):
            with self.subTest(outline=outline, year=year, floors=floors):
                self.assertIsNone(classify(home(outline, year=year, floors=floors)))

    def test_early_rows_have_a_layout_without_a_series_number(self):
        for feature in (home(box(0, 0, 77, 12)), home(year=1961, center=(25.26, 54.675))):
            choice = classify(feature)
            self.assertEqual(choice["series"], "Early slab")
            self.assertEqual(choice["family"], "panel-balcony")
            self.assertNotIn("1-464A", choice["label"])
        self.assertIsNone(classify(home(box(0, 0, 77, 15))))
        self.assertIsNone(classify(home(box(0, 0, 77, 12), floors=9)))
        self.assertIsNone(classify(home(box(0, 0, 77, 12), year=1958)))
        self.assertIsNone(classify(home(year=1961, center=(25.26, 54.72))))

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_completion_remains_separate_from_the_register(self):
        feature = home(street="Naugarduko", year=1961, center=(25.26, 54.675))
        feature["id"] = "building-osm-way-38883677"
        props = feature["properties"]
        props["activity"]["addresses"] = None
        self.assertNotIn("completion", classify(feature))
        props["activity"]["addresses"] = [dict(label="Naugarduko g. 55")]
        match = classify(feature)
        fabric = apply_series(feature, match)["properties"]["fabric"]
        self.assertEqual(fabric["renovation_project"]["completed"], "2025-10-01")
        self.assertEqual(fabric["renovation_project"]["source"], match["completion"]["source"])
        self.assertIn("RAL 7035", fabric["renovation_project"]["design_reference"])
        self.assertEqual(fabric["wall_color"], match["completion"]["design_wall_color"])
        self.assertEqual(fabric["facts"], props["fabric"]["facts"])
        self.assertNotIn("renovated", fabric["facts"])

    def test_completion_keeps_its_own_project_link(self):
        feature = home(street="Žirmūnų", year=1966)
        feature["id"] = "building-osm-way-52091520"
        feature["properties"]["activity"]["addresses"] = [dict(label="Žirmūnų g. 91")]
        match = classify(feature)
        self.assertEqual(match["family"], "panel-renovated")
        self.assertEqual(match["completion"]["source"], "https://renomap.apva.lt/project-VIJ81230/")
        self.assertNotIn("photo", match)

    def test_photo_requires_a_unique_address_and_the_reviewed_building(self):
        feature = home(box(0, 0, 77, 12))
        feature["id"] = "building-osm-way-000"
        addresses = feature["properties"]["activity"]["addresses"]
        addresses[:] = [dict(label="Apkasų g. 9")] * 2
        self.assertNotIn("photo", classify(feature))
        photos = json.loads((Path(__file__).parents[1] / "configs/vilnius-panel-colours.json").read_bytes())
        feature["id"] = next(k for k, v in photos.items() if v["address"] == "Apkasų g. 9")
        self.assertIn("APVA", classify(feature)["photo"]["reference"])
        addresses.append(dict(label="Apkasų g. 11"))
        self.assertNotIn("photo", classify(feature))
        addresses.pop()
        props = feature["properties"]
        props["year_built"] = props["fabric"]["facts"]["year_built"]["value"] = 1963
        self.assertNotIn("photo", classify(feature))
        props["year_built"] = props["fabric"]["facts"]["year_built"]["value"] = 1964
        props["fabric"]["facts"]["wall_colour"] = dict(value="grey")
        self.assertNotIn("photo", classify(feature))
        del props["fabric"]["facts"]["wall_colour"]
        props["fabric"]["facts"]["renovated"] = dict(source="lt-ntr-register", value=True, status="Observed")
        self.assertEqual(classify(feature)["family"], "panel-renovated")
        self.assertNotIn("photo", classify(feature))

    @unittest.skipUnless("panel-tower" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_painted_tower_end_does_not_change_wall_or_register(self):
        tower = home(box(0, 0, 23, 16), year=1975, floors=12)
        tower["id"] = "building-osm-way-149145299"
        base = apply_series(tower, classify(tower))["properties"]["fabric"]
        tower["properties"]["activity"]["addresses"] = [dict(label="Laisvės pr. 40")]
        match = classify(tower)
        painted = apply_series(tower, match)["properties"]["fabric"]
        self.assertEqual(painted["wall_color"], base["wall_color"])
        self.assertEqual(painted["gable_color"], match["photo"]["gable_color"])
        self.assertEqual(painted["balcony_color"], "#d6c9a1")
        self.assertEqual(painted["colour_reference"]["source"], match["photo"]["source"])
        self.assertEqual(painted["facts"], base["facts"])
        self.assertEqual(painted["evidence"], "Estimated")
        tower["properties"]["fabric"]["gable_color"] = "#bb8866"
        self.assertNotIn("photo", classify(tower))
        with self.assertRaises(ValueError):
            apply_series(tower, match)

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_entrance_paint_is_an_estimate_and_yields_to_existing_accents(self):
        feature = home(box(0, 0, 78, 12), year=1963)
        feature["id"] = "building-osm-way-52002268"
        props = feature["properties"]
        props["activity"]["addresses"] = [dict(label="P. Vileišio g. 27")]
        match = classify(feature)
        fabric = apply_series(feature, match)["properties"]["fabric"]
        self.assertEqual(fabric["entrance_color"], "#cda654")
        self.assertEqual(fabric["wall_color"], "#bcb4a7")
        self.assertNotIn("balcony_color", fabric)
        self.assertEqual(fabric["facts"], props["fabric"]["facts"])
        self.assertIn("photos 3 and 4", fabric["colour_reference"]["reference"])
        for field in ("entrance_color", "balcony_color"):
            copy = deepcopy(feature)
            copy["properties"]["fabric"][field] = "#353942"
            self.assertNotIn("photo", classify(copy))
            with self.assertRaises(ValueError):
                apply_series(copy, match)
            props_copy = deepcopy(feature)
            props_copy["properties"]["fabric"]["facts"][field] = dict(value="#353942", status="Observed")
            self.assertNotIn("photo", classify(props_copy))

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_renovation_photos_respect_known_paint_and_newer_work(self):
        feature = renovated()
        feature["id"] = "building-osm-way-39122211"
        props = feature["properties"]
        props["year_built"] = props["fabric"]["facts"]["year_built"]["value"] = 1961
        props["activity"]["addresses"] = [dict(label="Vytenio g. 39")]
        props["fabric"]["facts"]["renovated_year"]["value"] = 2019
        self.assertNotIn("photo", classify(feature))
        props["fabric"]["wall_color"] = "#c4d1da"
        match = classify(feature)
        result = apply_series(feature, match)["properties"]["fabric"]
        self.assertEqual(result["wall_color"], match["photo"]["wall_color"])
        props["fabric"]["facts"]["renovated_year"]["value"] = 2025
        self.assertNotIn("photo", classify(feature))

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_photographed_plaster_keeps_the_registered_finish(self):
        feature = plastered()
        feature["id"] = "building-osm-way-52091522"
        props = feature["properties"]
        props["year_built"] = props["fabric"]["facts"]["year_built"]["value"] = 1966
        props["activity"]["addresses"] = [dict(label="Žirmūnų g. 85")]
        painted = apply_series(feature, classify(feature))["properties"]["fabric"]
        self.assertIn("DNM-AM-IP-02101", painted["colour_reference"]["source"])
        self.assertEqual(painted["wall_color"], "#c4b197")
        self.assertEqual(painted["wall_finish"], "plaster")
        self.assertEqual(painted["evidence"], "Estimated")
        self.assertEqual(painted["facts"], props["fabric"]["facts"])
        props["activity"]["addresses"].append(dict(label="Žirmūnų g. 83"))
        self.assertNotIn("photo", classify(feature))

    def test_photo_references_are_traceable_and_only_use_full_colour_codes(self):
        photos = json.loads((Path(__file__).parents[1] / "configs/vilnius-panel-colours.json").read_bytes())
        for key, row in photos.items():
            with self.subTest(key=key):
                self.assertTrue(row["source"].startswith("https://"))
                self.assertTrue(row["reference"] and row["address"])
                self.assertIn(row["family"], {"panel-balcony", "panel-loggia", "panel-tower",
                                             "panel-relief", "panel-renovated"})
                keys = {"wall_color", "gable_color"}.intersection(row)
                self.assertTrue(keys)
                for field in keys:
                    self.assertRegex(row[field], "^#[0-9a-f]{6}$")

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_unlisted_streets_and_addressless_sections_agree(self):
        tones = set()
        for addresses in (None, [], [dict(label="Example g. 42")]):
            feature = plastered()
            feature["properties"]["activity"]["addresses"] = addresses
            tones.add(apply_series(feature, classify(feature))["properties"]["fabric"]["wall_color"])
        self.assertEqual(len(tones), 1)

    def test_plaster_does_not_imply_a_renovation(self):
        choice = classify(plastered())
        self.assertEqual((choice["family"], choice["wall_finish"]), ("panel-balcony", "plaster"))
        self.assertIn("plaster", choice["label"])
        self.assertNotIn("renovation", choice["reason"])
        for change in (dict(source="elsewhere"), dict(value="stone"), dict(conflict=True), dict(status="Estimated")):
            feature = plastered()
            feature["properties"]["fabric"]["facts"]["finish"].update(change)
            self.assertIsNone(classify(feature))
        for change in (dict(review=True), dict(variant="special"), dict(wall_color="#ababab"),
                       dict(rule="finish-plaster"), dict(wall_finish="stone")):
            feature = plastered()
            feature["properties"]["fabric"].update(change)
            self.assertIsNone(classify(feature))

    def test_only_observed_register_concrete_can_bypass_the_base_finish_vocabulary(self):
        feature = home(STEPPED, floors=9, **JUSTINISKES)
        facts = feature["properties"]["fabric"]["facts"]
        concrete = dict(value="concrete", source="lt-ntr-register", status="Observed", unread=True)
        facts["finish"] = concrete
        before = deepcopy(feature)
        self.assertEqual(classify(feature)["family"], "panel-relief")
        self.assertEqual(feature, before)
        for change in (dict(value="metal"), dict(value="unknown"), dict(source="unknown"),
                       dict(status="Estimated"), dict(conflict={"scene": "brick"}), dict(unread="yes")):
            with self.subTest(change=change):
                facts["finish"] = dict(concrete, **change)
                self.assertIsNone(classify(feature))
        facts["finish"] = concrete
        facts["floors"]["unread"] = True
        self.assertIsNone(classify(feature))
        for other in (plastered(), renovated()):
            other["properties"]["fabric"]["facts"]["finish"]["unread"] = True
            self.assertIsNone(classify(other))

    def test_only_compatible_concrete_mapping_passes(self):
        mapped = dict(wall_material="concrete", source="fixture")
        feature = home()
        feature["properties"]["finish"] = mapped
        self.assertEqual(classify(feature)["family"], "panel-balcony")
        for change in (dict(wall_color="blue"), dict(wall_material="block"), dict(roof_material="metal")):
            feature["properties"]["finish"] = dict(mapped, **change)
            self.assertIsNone(classify(feature))
        for feature in (plastered(), renovated()):
            feature["properties"]["finish"] = mapped
            self.assertIsNone(classify(feature))

    def test_completion_requires_both_address_and_footprint_and_clear_evidence(self):
        feature = home(street="Minties", year=1966)
        props = feature["properties"]
        props["activity"]["addresses"] = [dict(label="Minties g. 12")] * 2
        self.assertNotIn("completion", classify(feature))
        feature["id"] = "building-osm-way-49047076"
        match = classify(feature)
        self.assertEqual(match["family"], "panel-renovated")
        self.assertEqual(match["completion"]["completed"], "2025-06-11")
        self.assertIn("amiestas.lt", match["completion"]["source"])
        props["activity"]["addresses"].append(dict(label="Minties g. 14"))
        self.assertNotIn("completion", classify(feature))
        props["activity"]["addresses"].pop()
        props["fabric"]["facts"]["floors"]["conflict"] = True
        self.assertIsNone(classify(feature))

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_recorded_plaster_keeps_an_independently_verified_completion(self):
        for feature in (home(), plastered()):
            feature["id"] = "building-osm-way-49047076"
            feature["properties"]["activity"]["addresses"] = [dict(label="Minties g. 12")]
            facts = deepcopy(feature["properties"]["fabric"]["facts"])
            match = classify(feature)
            self.assertEqual(match["family"], "panel-renovated")
            fabric = apply_series(feature, match)["properties"]["fabric"]
            self.assertEqual(fabric["facts"], facts)
            self.assertEqual(fabric["renovation_project"]["completed"], "2025-06-11")
            self.assertIn("amiestas.lt", fabric["renovation_project"]["source"])

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_plaster_is_written_without_changing_the_register_or_inputs(self):
        feature = plastered()
        before = deepcopy(feature)
        fabric = apply_series(feature, classify(feature))["properties"]["fabric"]
        self.assertEqual(fabric["wall_finish"], "plaster")
        self.assertEqual(fabric["facts"], before["properties"]["fabric"]["facts"])
        self.assertNotIn("renovated", fabric["facts"])
        self.assertEqual(feature, before)

    @unittest.skipUnless("panel-renovated" in WALL_PALETTES, "Requires the paired engine palettes")
    def test_only_reproducible_default_colours_are_replaced(self):
        original = ("#ead9a0", "#e2b8a2", "#cfdcc6", "#c4d1da", "#e6ddcc")
        tones = set()
        for i in range(10):
            feature = dict(renovated(), id=f"test-block-{i}")
            color = original[seed_for(feature["id"]) % len(original)]
            fabric = feature["properties"]["fabric"]
            fabric["wall_color"] = color
            tones.add(apply_series(feature, classify(feature))["properties"]["fabric"]["wall_color"])
            self.assertEqual(fabric["wall_color"], color)
            fabric["facts"]["wall_color"] = dict(value=color, status="Observed", source="fixture")
            self.assertEqual(apply_series(feature, classify(feature))["properties"]["fabric"]["wall_color"], color)
        self.assertEqual(len(tones), 1)
        self.assertTrue(tones.isdisjoint(original))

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
        feature = home(box(0, 0, 71, 15), **dict(LAZDYNAI, year=1979))
        self.assertEqual(classify(feature)["score"], 8)
        addresses = feature["properties"]["activity"]["addresses"]
        addresses.append(dict(label="Architektų g. 39A"))
        self.assertEqual(classify(feature)["score"], 8)
        for other in (dict(label="Laisvės pr. 39"), dict(label="Kita g. 39"), dict(label="Architektų pr. 39"),
                      dict(label="Architektų g. "), dict(label="Architektų g. unknown"), {}, dict(label=42), None):
            with self.subTest(other=other):
                addresses[1] = other
                self.assertIsNone(classify(feature))

    def test_short_early_rows_require_a_rectangular_five_storey_plan(self):
        short = box(0, 0, 35.8, 12)
        for year in (1967, 1968):
            match = classify(home(rotate(short, 31), year=year))
            self.assertEqual((match["series"], match["family"]), ("Early slab", "panel-balcony"))
            self.assertNotIn("series", match["label"])
        for outline, year, floors in (
            (short, 1966, 5), (short, 1969, 5), (short, 1967, 9),
            (box(0, 0, 34.9, 12), 1967, 5), (box(0, 0, 37.1, 12), 1967, 5),
            (box(0, 0, 35.8, 12.6), 1967, 5), (short.difference(box(0, 0, 1, 1)), 1967, 5),
        ):
            with self.subTest(outline=outline, year=year, floors=floors):
                self.assertIsNone(classify(home(outline, year=year, floors=floors)))

    def test_unequal_sections_need_a_matching_step_on_both_faces(self):
        short = box(0, 0, 39, 12)
        pair = short.union(box(39, 4, 110, 16))
        for outline, year in (
            (box(0, 0, 35.7, 12).union(box(35.7, 2.5, 107, 14.5)), 1968),
            (pair, 1969), (pair.union(box(107, 1, 110, 4)), 1970),
            (short.union(box(39, 4, 142, 16)), 1971),
        ):
            with self.subTest(outline=outline, year=year):
                points = list(outline.exterior.coords)[:-1]
                for ring in (points, list(reversed(points[2:] + points[:2]))):
                    match = classify(home(rotate(Polygon(ring), 32), year=year))
                    self.assertEqual((match["series"], match["family"]), ("Offset row", "panel-loggia"))
                    self.assertNotIn("series", match["label"])
        for outline, year, floors in (
            (pair, 1967, 5), (pair, 1972, 5), (pair, 1970, 9),
            (short.union(box(39, 4, 106, 16)), 1970, 5),
            (short.union(box(39, 6, 110, 18)), 1970, 5),
            (pair.difference(box(0, 10, 8, 12)), 1970, 5),
        ):
            with self.subTest(outline=outline, year=year, floors=floors):
                self.assertIsNone(classify(home(outline, year=year, floors=floors)))

    def test_new_row_plans_respect_register_and_finish_evidence(self):
        pair = box(0, 0, 39, 12).union(box(39, 4, 110, 16))
        for outline, year in ((box(0, 0, 35.8, 12), 1967), (pair, 1970)):
            with self.subTest(year=year):
                feature = home(outline, year=year)
                fabric = feature["properties"]["fabric"]
                facts = fabric["facts"]
                facts["renovated"] = dict(value=True, source="lt-ntr-register", status="Observed")
                self.assertEqual(classify(feature)["family"], "panel-renovated")
                del facts["renovated"]
                fabric.update(family="rendered", rule="register-rendered-block", evidence="Derived")
                facts["finish"] = dict(value="plaster", source="lt-ntr-register", status="Observed")
                self.assertEqual(classify(feature)["wall_finish"], "plaster")
                facts["wall"]["conflict"] = True
                self.assertIsNone(classify(feature))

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
