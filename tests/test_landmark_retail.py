import json
import math
import unittest
from pathlib import Path

from harness.architecture import Model
from harness.landmark_retail import retail_store
from harness import retail

ROOT = Path(__file__).resolve().parents[1]
RING = [(-20, -10), (20, -10), (20, 10), (-20, 10), (-20, -10)]
ANCHORS = {"nw": (-20, -10), "ne": (20, -10), "se": (20, 10), "sw": (-20, 10), "p": (0, 25),
           "y0": (-5, -10), "y1": (5, -10), "y2": (5, -2), "y3": (-5, -2)}


def build(**params):
    model = Model()
    retail_store(model, dict(ring=RING, id="test", anchors=ANCHORS, params=params))
    return model


def letters(model):
    return [p for p in model.parts if p["kind"] == "fascia-letters"]


class RetailStoreTest(unittest.TestCase):
    def test_body_plane_roof_and_raised_volume(self):
        model = build(body=dict(height_m=7.5, color="#888888", top=dict(plane=dict(origin="sw", z0_m=7.5, rise_per_m=-.1,
                                                                                    bearing_deg=0), min_m=5.8)),
                      volumes=[dict(ring=["y0", "y1", "y2", "y3"], top=dict(height_m=12), color="#f5cf1d")])
        ys = [v[1] for p in model.parts for v in p.get("vertices", [])]
        self.assertAlmostEqual(max(ys), 12.02, places=2)
        roof = [v[1] for p in model.parts if p["kind"] == "mesh" and p["color"] != "#f5cf1d" for v in p["vertices"]
                if v[1] > 1]
        self.assertAlmostEqual(min(roof), 5.8, places=1)  # the north wall top: 7.5 - 0.1 x 20 m, clamped at 5.8
        self.assertEqual(model.massing["body"]["height_m"], 7.5)

    def test_letters_face_outward_and_read_left_to_right(self):
        # The north wall: the viewer stands north looking south, so the first run sits to the east.
        model = build(body=dict(height_m=8, color="#888888"),
                      fronts=[dict(edge=["nw", "ne"], items=[dict(kind="letters", s=20, y=6, height=1.0,
                                                                  runs=[["MA", "#2b4ea2"], ["X", "#d8333d"],
                                                                        ["IMA", "#2b4ea2"]])])])
        runs = letters(model)
        self.assertEqual([r["text"] for r in runs], ["MA", "X", "IMA"])
        self.assertGreater(runs[0]["center"][0], runs[2]["center"][0])
        for run in runs:
            self.assertAlmostEqual(math.sin(run["yaw"]), 0, places=5)
            self.assertAlmostEqual(math.cos(run["yaw"]), -1, places=5)  # facing north (-z)
            self.assertLess(run["center"][2], -10)

    def test_pylon_carries_marks_on_both_faces(self):
        model = build(body=dict(height_m=7, color="#888888"),
                      pylons=[dict(at="p", yaw_deg=180, height_m=7, width_m=1.6, color="#3b4148",
                                   items=[dict(kind="roundel", y=6, size=1.5, square="#0f4ea3", disc="#ffe500",
                                               ring="#e2101b", text="LIDL", text_color="#0f4ea3")])])
        words = letters(model)
        self.assertEqual(len(words), 2)
        self.assertNotAlmostEqual(words[0]["center"][2], words[1]["center"][2])

    def test_unknown_item_is_refused(self):
        with self.assertRaises(ValueError):
            build(body=dict(height_m=7, color="#888888"), fronts=[dict(edge=["nw", "ne"], items=[dict(kind="neon")])])


class RetailProfileTest(unittest.TestCase):
    def test_written_architecture_is_current(self):
        profile = json.loads((ROOT / "configs/vilnius-retail.json").read_text())
        written = json.loads((ROOT / "configs" / profile["architecture_file"]).read_text())
        self.assertEqual(written, retail.architecture(profile))

    def test_tokens_resolve_and_unknown_tokens_fail(self):
        profile = dict(chains=dict(c=dict(colors=dict(blue="#0000ff"), formats=dict(X=dict(values=dict(board="#ffffff"))))),
                       sites=[dict(chain="c", format="X", host="h", name="n", area="a", anchors={}, sources=[], evidence="",
                                   params=dict(body=dict(color="@blue", roof_color="@board")))])
        params = retail.architecture(profile)[0]["params"]
        self.assertEqual(params["body"], dict(color="#0000ff", roof_color="#ffffff"))
        profile["sites"][0]["params"]["body"]["color"] = "@green"
        with self.assertRaises(ValueError):
            retail.architecture(profile)


class PyramidVolumeTest(unittest.TestCase):
    RING = ["y0", "y1", "y2", "y3"]

    def build(self, **top):
        return build(body=dict(height_m=8, color="#888888"),
                     volumes=[dict(ring=self.RING, base_m=0, top=top, color="#3a5f8f", roof_color="#5b86b8")])

    def test_base_wall_apex_and_outward_faces(self):
        model = self.build(apex_m=5.5, wall_m=1.2)
        glass = [p for p in model.parts if p["kind"] == "mesh" and p["color"] == "#5b86b8"]
        walls = [p for p in model.parts if p["kind"] == "mesh" and p["color"] == "#3a5f8f"]
        self.assertTrue(glass and walls)
        ys = [v[1] for p in glass for v in p["vertices"]]
        self.assertAlmostEqual(max(ys), 5.5)
        self.assertAlmostEqual(min(ys), 1.2)
        self.assertAlmostEqual(min(v[1] for p in walls for v in p["vertices"]), 0)
        cx, cz = 0, -6  # the centroid of y0..y3
        for part in glass + walls:
            V = part["vertices"]
            for a, b, c in part["faces"]:
                (ax, ay, az), (bx, by, bz), (qx, qy, qz) = V[a], V[b], V[c]
                n = ((by - ay) * (qz - az) - (bz - az) * (qy - ay), (bz - az) * (qx - ax) - (bx - ax) * (qz - az),
                     (bx - ax) * (qy - ay) - (by - ay) * (qx - ax))
                self.assertGreater(sum(x * x for x in n), 1e-9)  # not degenerate
                mx, mz = (ax + bx + qx) / 3 - cx, (az + bz + qz) / 3 - cz
                self.assertGreaterEqual(n[0] * mx + n[2] * mz, -1e-9)  # outward
                if part in glass:
                    self.assertGreater(n[1], 0)  # the roof faces look up

    def test_impossible_heights_and_unsupported_rings_are_refused(self):
        with self.assertRaises(ValueError):
            self.build(apex_m=1.0, wall_m=1.2)
        with self.assertRaises(ValueError):
            self.build(apex_m=5.0, wall_m=-1.0)
        self.RING = ["y0", "y2", "y1", "y3"]  # a bow tie
        with self.assertRaises(ValueError):
            self.build(apex_m=5.0)


class TenantNegativeTest(unittest.TestCase):
    def test_no_freestanding_model_or_sign_on_a_tenant_host(self):
        # Mall food courts, street units and tenants never get a chain model or a chain sign on their host.
        profile = json.loads((ROOT / "configs/vilnius-retail.json").read_text())
        held = {}
        for folder in ("claude-mcdonalds-2026-12-16", "claude-retail-c4-2026-12-16", "claude-retail-c3-2026-12-16"):
            path = ROOT / "docs/evidence" / folder / "sites.json"
            if path.exists():
                for site in json.loads(path.read_text()):
                    if site.get("hold"):
                        held[site["host"]] = site["hold"]
        modelled = {s["host"] for s in profile["sites"]} | {s["host"] for s in profile.get("signs", [])}
        self.assertFalse(modelled & set(held), sorted(modelled & set(held)))
        tenants = [h for h, why in held.items() if "tenant" in why or "food-court" in why]
        self.assertTrue(tenants)  # the McDonald's mall units are listed as held
