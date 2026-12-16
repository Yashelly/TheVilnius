"""Outlet, roundabout, clock and tower regression checks for the combined Vilnius scene."""
import json
import unittest
from unittest.mock import patch

from harness import cli
from harness.architecture import Model, architecture_catalogs
from harness.context import ROOT, area
from harness.landmark_generic import tiered_tower
from harness.landmark_gerosios import velga_tower, velga_wing
from harness.landmark_vilnius_philharmonic import vilnius_outlet_parking
from harness.streetscape import _clock_turret


class CityCompletion(unittest.TestCase):
    def test_interrupted_build_stops_the_bundle(self):
        with patch("sys.argv", ["city", "build", "vilnius", "--offline"]), \
                patch.object(cli, "build", side_effect=KeyboardInterrupt), self.assertRaises(SystemExit) as result:
            cli.main()
        self.assertEqual(result.exception.code, 130)

    def test_clock_is_translated_with_the_turret(self):
        model = Model()
        spec = dict(width_m=4, rise_m=10, bearing_deg=0, wall_color="#bbaa99",
                    trim_color="#ddccbb", roof_color="#557799")
        _clock_turret(model, (15, -5), 20, spec)
        discs = [p for p in model.parts if p["kind"]=="mesh" and p["color"]=="#262b2c"]
        self.assertEqual(len(discs), 4)
        for part in discs:
            x,y,z = part["vertices"][0]
            self.assertAlmostEqual(y, 28)
            self.assertAlmostEqual((x-15)**2+(z+5)**2, 2.066**2, places=3)
        with self.assertRaisesRegex(ValueError, "proportions"):
            _clock_turret(Model(), (0,0), 0, dict(spec, rise_m=1))

    def test_pyramid_flats_align_with_square_support(self):
        model = Model()
        tiered_tower(model, dict(id="sample", ring=[(0,0),(1,0),(1,1),(0,1)], params=dict(
            yaw_deg=12, tiers=[dict(plan="square",width_m=5,height_m=10,color="#533333")],
            cap=dict(kind="pyramid", height_m=3, color="#653323"))))
        shaft, cap = model.parts
        self.assertEqual(shaft["yaw"], cap["yaw"])
        self.assertEqual(shaft["top"], cap["bottom"])

    def test_existing_sports_sites_use_their_owners(self):
        city = area("vilnius")["details"]
        self.assertEqual(len(set(city)),len(city))
        for study, key in [("builders-stadium","virsuliskes-blocks"), ("sietuva-stadium","justiniskes-east")]:
            src, dst = area(study), area(key)
            self.assertIn(key,city)
            self.assertNotIn(study,city)
            self.assertIn(src["landmarks"][0],dst["landmarks"])
            self.assertTrue(set(src["sports_surfaces"]) <= set(dst["sports_surfaces"]))
            specs = [s for _, items in architecture_catalogs(dst,(ROOT/"configs").joinpath) for s in items]
            for spec in json.loads((ROOT/"configs"/src["architecture_file"]).read_bytes()):
                self.assertEqual(specs.count(spec), 1)

    def test_outlet_vault_edges_join_and_land_on_the_frame(self):
        model = Model()
        vilnius_outlet_parking(model, dict(
            ring=[(-40, -60), (40, -60), (40, 60), (-40, 60)],
            anchors=dict(cover_n=(0, -20), cover_s=(0, 20), parking_n=(0, -48), parking_s=(0, 48))))
        ribs = [p for p in model.parts if p["kind"] == "beam" and p["sides"] == 5]
        for x in (-10, 10):
            edge = [p for p in ribs if p["start"][0] == x]
            self.assertEqual(len(edge), 32)
            for a, b in zip(edge, edge[1:]):
                self.assertEqual(a["end"], b["start"])
            self.assertEqual([p["start"][1] for p in edge[::8]], [10.25]*4)
            self.assertEqual([p["start"][1] for p in edge[4::8]], [11.65]*4)

    def test_velga_tower_and_low_wing_keep_separate_roofs(self):
        ring = [(-12, -20), (12, -20), (12, 20), (-12, 20)]
        for recipe, height in ((velga_tower, 44.8), (velga_wing, 16)):
            model = Model()
            recipe(model, dict(ring=ring, height=height))
            roof = [p for p in model.parts if p["kind"] == "mesh" and p["color"] == "#616571"]
            self.assertEqual({y for part in roof for x,y,z in part["vertices"]}, {height})
            boxes = [p for p in model.parts if p["kind"] == "box" and p["color"] == "#c8cbcb"]
            self.assertEqual(len(boxes), 4 if recipe is velga_tower else 0)
            for p in boxes:
                self.assertAlmostEqual(p["center"][1] - p["size"][1]/2, height)
