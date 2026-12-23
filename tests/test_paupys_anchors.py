"""Exercise the explicit historical canopy separately from mapped courtyard rings."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import unittest

from shapely.geometry import Polygon, box, mapping
from shapely.ops import unary_union

from harness.architecture import Model, compile_architecture
from harness.landmark_paupys import _ARCHIVE, _GLASS, paupys_market


def reviewed_frame():
    # Synthetic envelope around the rounded local canopy coordinates.
    # Historical ring from OpenStreetMap contributors, relation 10546998, ODbL 1.0.
    corners = [(-21.94, 3.71), (13.72, 10.04), (18.85, -7.91), (-19.43, -8.52)]
    return dict(id="building-osm-way-761015593", floors=3, height=9.6,
                ring=[(-28.5, -18.25), (28.5, -18.25), (28.5, 18.25), (-28.5, 18.25)],
                anchors={f"courtyard{i}": p for i, p in enumerate(corners)},
                params={"archived_courtyard": dict(_ARCHIVE)})


def projected(model, colors):
    triangles = []
    for part in model.parts:
        if part["kind"] == "mesh" and part["color"] in colors:
            points = [(x, z) for x, _, z in part["vertices"]]
            triangles.extend(Polygon([points[i] for i in face]) for face in part["faces"])
    return unary_union(triangles)


class PaupysAnchors(unittest.TestCase):
    def test_alternate_catalog_projects_the_archived_anchors(self):
        refs = Path(__file__).resolve().parents[1] / "docs" / "references"
        context = SimpleNamespace(config={"id": "paupys", "architecture_file": "paupys-market-way.json"},
                                  bbox=(25.292, 54.6745, 25.309, 54.6791), reference=refs.joinpath)
        # A synthetic rectangular shell around the four geographic anchors.
        shell = box(25.302528, 54.678396, 25.303414, 54.678724)
        feature = dict(id="building-osm-way-761015593", geometry=mapping(shell),
                       properties={"floors": 3, "height_m": 9.6})
        original = deepcopy(feature)
        [model] = compile_architecture(context, {"features": [feature]}, {"features": []})
        self.assertEqual(feature, original)
        self.assertEqual(model["target"], feature["id"])
        self.assertIn(_ARCHIVE["source"], [s["url"] for s in model["sources"]])
        glass = projected(SimpleNamespace(parts=model["parts"]), _GLASS)
        self.assertAlmostEqual(glass.area, 571.15, delta=.1)

    def test_only_the_model_gets_a_courtyard(self):
        frame = reviewed_frame()
        original = deepcopy(frame)
        model = Model()
        paupys_market(model, frame)
        self.assertEqual(frame, original)
        glass = projected(model, _GLASS)
        roof = projected(model, {"#4d5552"})
        self.assertTrue(glass.equals(Polygon(list(frame["anchors"].values()))))
        self.assertEqual(glass.intersection(roof).area, 0)
        self.assertTrue(roof.union(glass).equals(Polygon(frame["ring"])))
        posts = [tuple(part["center"]) for part in model.parts if part["kind"] == "box"]
        self.assertEqual(len(posts), 4)
        self.assertEqual(len(set(posts)), 4)

    def test_original_relation_uses_its_native_ring(self):
        frame = reviewed_frame()
        ring = list(frame.pop("anchors").values())
        frame.pop("params")
        frame.update(id="building-osm-relation-10546998", interior_rings=[ring + [ring[0]]])
        model = Model()
        paupys_market(model, frame)
        self.assertTrue(projected(model, _GLASS).equals(Polygon(ring)))

    def test_missing_or_unreviewed_provenance(self):
        for value in (None, {}, dict(_ARCHIVE, source="another relation"), dict(_ARCHIVE, tile_sha256="changed")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                paupys_market(Model(), dict(reviewed_frame(), params={"archived_courtyard": value}))

    def test_wrong_host_or_conflicting_native_courtyard(self):
        for change in (dict(id="building-osm-way-1590307080"), dict(floors=2), dict(height=6),
                       dict(interior_rings=[list(reviewed_frame()["anchors"].values())])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                paupys_market(Model(), dict(reviewed_frame(), **change))

    def test_missing_extra_or_nonfinite_points(self):
        good = reviewed_frame()["anchors"]
        for anchors in ({}, dict(list(good.items())[1:]), dict(good, courtyard4=(0, 0)),
                        dict(good, courtyard1=(float("nan"), 1)), dict(good, courtyard2=[2])):
            with self.subTest(anchors=anchors), self.assertRaises(ValueError):
                paupys_market(Model(), dict(reviewed_frame(), anchors=anchors))

    def test_partial_or_displaced_roof_is_not_inferred(self):
        good = reviewed_frame()["anchors"]
        for anchors in (dict(good, courtyard1=good["courtyard2"], courtyard2=good["courtyard1"]),
                        {k: (x - 3, z) for k, (x, z) in good.items()},
                        {k: (x * 0.8, z) for k, (x, z) in good.items()}):
            with self.subTest(anchors=anchors), self.assertRaises(ValueError):
                paupys_market(Model(), dict(reviewed_frame(), anchors=anchors))

    def test_new_shell_extent_requires_another_review(self):
        with self.assertRaises(ValueError):
            paupys_market(Model(), dict(reviewed_frame(), ring=[(-35, -20), (35, -20), (35, 20), (-35, 20)]))

    def test_missing_both_ring_and_review_is_still_an_error(self):
        with self.assertRaises(ValueError):
            paupys_market(Model(), dict(reviewed_frame(), anchors={}, params={}))
