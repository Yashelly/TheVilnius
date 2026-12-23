import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from shapely.geometry import box, mapping

from harness.building_activity import apply_residential_facades, compile_activity
from harness.scene_tiles import split_feature


class ResidentialFacadeTests(unittest.TestCase):
    def setUp(self):
        self.review = dict(family="plaster", record="home", floors=2, footprint_area_m2=480,
                           source="https://example.org/building", evidence="Rendered upper floors")
        self.props = dict(building_type="retail", floors=2, footprint_area_m2=480,
                          fabric=dict(context="historic", family="hall", roof="hipped"),
                          finish=dict(wall_color="#eeddbb", roof_color="#cc5533"),
                          activity=dict(registeredPurposes=[dict(code=140, record="home", label="Apartments")]))
        self.feature = dict(id="shop", properties=self.props, geometry=mapping(box(0, 0, 3, 3)))
        self.scene = dict(buildings=dict(features=[self.feature]), sources=[],
                          metrics=dict(buildings=dict(fabric_families={"hall": 1})))

    def apply(self, floors=None, ambiguous=()):
        apply_residential_facades(self.scene, {"shop": self.review},
                                  {"home": [2]} if floors is None else floors, ambiguous)

    def test_activity_keeps_the_shop_and_does_not_send_evidence_in_render_tiles(self):
        self.props.pop("activity")
        self.props.update(_activity_tags={"building": "retail"}, footprint_source="fixture")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "fabric.json").write_text(json.dumps({
                "activity_file": "activity.json", "areas": {"pilot": {"residential_facades": {"shop": self.review}}}
            }))
            (root / "activity.json").write_text(json.dumps({"registered_uses": {"residential": [140]}}))
            (root / "use.json").write_text(json.dumps({"_data": [{"pask_tipas": 140, "pask_pav_i_en": "Apartments"}]}))
            (root / "osm.xml").write_text('<osm><node id="3" lat="1" lon="1"><tag k="shop" v="bakery"/>'
                                          '<tag k="level" v="0"/><tag k="opening_hours" v="24/7"/></node></osm>')
            ctx = SimpleNamespace(config=dict(id="pilot", building_fabric_file="fabric.json"),
                                  bbox=(0, 0, 3, 3), reference=lambda name: root / name,
                                  fetch=lambda key, _: root / ("osm.xml" if key.endswith(".xml") else "use.json"),
                                  records={"osm-fixture.xml": {"cached_at_utc": "2026-12-01"}})
            with patch("harness.building_activity.bbox_key", return_value="fixture"), patch(
                    "harness.building_activity.registered_points", return_value=[(1, 1, 140, "home", "2026-12-01", 2)]):
                signed = deepcopy(self.scene)
                compile_activity(ctx, self.scene)
                ctx.config["business_signs"] = {"names": True}
                compile_activity(ctx, signed)
        self.assertEqual(signed["buildings"]["features"][0]["properties"]["fabric"]["family"], "hall")
        self.assertEqual(self.props["activity"]["use"], "retail")
        self.assertEqual(self.props["buildingLight"], {"profile": "retail", "groundHours": "24/7"})
        self.assertEqual(self.props["finish"], dict(wall_color="#eeddbb", roof_color="#cc5533"))
        self.assertEqual(self.scene["metrics"]["buildings"]["fabric_families"], {"plaster": 1})
        render, detail = split_feature("buildings", self.feature)
        self.assertEqual(render["properties"]["fabric"], {"family": "plaster", "roof": "hipped"})
        self.assertEqual(detail["properties"]["fabric"]["residentialReview"], self.review)

    def test_station_uses_photo_family_and_keeps_roof(self):
        self.props.update(building_type="yes", fabric=dict(context="station", family="hall", roof="flat"))
        self.review["family"] = "brick"
        self.apply()
        self.assertEqual(self.props["fabric"]["family"], "brick")
        self.assertEqual(self.props["fabric"]["roof"], "flat")
        self.assertNotIn("wall_material", self.props["finish"])

    def test_vilnius_profiles_match_reviewed_footprints(self):
        configs = Path(__file__).resolve().parents[1] / "configs"
        spec = json.loads((configs / "vilnius-building-fabric.json").read_bytes())
        activity = json.loads((configs / spec["activity_file"]).read_bytes())
        self.assertIn(140, activity["registered_uses"]["residential"])
        cases = [
            ("old-town", "building-osm-relation-15097700", "109402844011", 2, 479.4, "plaster"),
            ("stotis", "building-osm-way-229892396", "109400724056", 4, 474.0, "plaster"),
            ("stotis", "building-osm-way-84203330", "109400730016", 3, 720.0, "brick"),
        ]
        for area, key, record, floors, size, family in cases:
            with self.subTest(key=key):
                config = json.loads((configs / (area + ".json")).read_bytes())
                self.assertFalse(config.get("business_signs"))
                profile = spec["areas"][area]
                self.feature["id"] = key
                self.props.update(building_type="retail" if area == "old-town" else "yes",
                                  floors=floors, footprint_area_m2=size,
                                  fabric=dict(context=profile["default"], family="hall"))
                self.props["activity"]["registeredPurposes"][0]["record"] = record
                apply_residential_facades(self.scene, profile["residential_facades"], {record: [floors]}, [])
                self.assertEqual(self.props["fabric"]["family"], family)
        self.assertNotIn("building-osm-way-77923878", spec["areas"]["stotis"]["residential_facades"])

    def test_keep_existing_class_when_the_evidence_changes(self):
        base = deepcopy(self.scene)
        record = dict(code=140, record="home", label="Apartments")
        for change in (dict(building_type="warehouse"), dict(floors=None), dict(floors=3),
                       dict(footprint_area_m2=580), dict(finish={"wall_material": "wood"}),
                       dict(education={"kind": "school"}), dict(activity={}),
                       dict(activity={"registeredPurposes": [record, record]}),
                       dict(activity={"registeredPurposes": [dict(record, label=None)]}),
                       dict(activity={"registeredPurposes": [dict(record, code=224)]}),
                       dict(activity={"registeredPurposes": [dict(record, record="different")]}),
                       dict(fabric=dict(context="historic", family="office", roof="flat"))):
            with self.subTest(change=change):
                self.scene = deepcopy(base)
                self.scene["buildings"]["features"][0]["properties"].update(change)
                original = deepcopy(self.scene)
                self.apply()
                self.assertEqual(self.scene, original)
        for storeys in ({}, {"home": [None]}, {"home": [3]}, {"home": [2, 2]}):
            self.scene = deepcopy(base)
            self.apply(storeys)
            self.assertEqual(self.scene, base)
        self.apply(ambiguous=[dict(record="NTR second", candidates=["shop", "other"])])
        self.assertEqual(self.scene, base)
        self.scene["architecture"] = [dict(target="shop")]
        self.apply()
        self.assertEqual(self.scene["buildings"], base["buildings"])
