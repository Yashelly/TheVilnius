"""Regression checks for the two connected market roof ramps and tile orientation."""

import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from shapely.geometry import LineString, Point, shape

from harness.context import ROOT
from harness.geography_skadi import build_skadi_terrain


class SkadiTests(unittest.TestCase):
    def test_degree_boundary_and_north_first_rows(self):
        class Fixture:
            bbox = (24.9995, 54.25, 25.0005, 54.75)

            def fetch(self, key, url):
                east = int("E025" in key)
                grid = np.array([[10, 11], [0, 1]], dtype='>i2')
                path = Path(cache) / key.split('/')[-1]
                with gzip.open(path, 'wb') as stream:
                    stream.write((grid + east).astype('>i2').tobytes())
                return path

        with TemporaryDirectory() as cache:
            terrain, metrics = build_skadi_terrain(Fixture())
        samples = np.array(terrain['elevations']).reshape(terrain['rows'], terrain['columns'])
        self.assertEqual(len(metrics['terrain']['tiles']), 2)
        np.testing.assert_allclose(samples[0], 8.5, atol=.01)
        np.testing.assert_allclose(samples[-1], 3.5, atol=.01)


class GariunaiTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "generated/gariunai/scene.json").exists(), "Build the Gariūnai area first.")
    def test_both_ramps_connect_to_the_roof_network(self):
        scene = json.loads((ROOT / "generated/gariunai/scene.json").read_text())
        access = [f for f in scene["geography"]["features"] if "roof_access" in f["properties"]]
        ramps = [f for f in access if not f["properties"]["roof_access"].get("level")]
        self.assertEqual({bool(f["properties"]["roof_access"].get("descending")) for f in ramps}, {False, True})
        self.assertEqual(len(ramps), 2)
        target = scene["architecture"][0]["target"]
        self.assertEqual({f["properties"]["roof_access"]["target"] for f in access}, {target})
        deck = next(shape(f["geometry"]) for f in scene["buildings"]["features"] if f["id"] == target)
        aisles = [LineString(f["geometry"]["coordinates"]) for f in access if f not in ramps]
        for ramp in ramps:
            reverse = ramp["properties"]["roof_access"].get("descending")
            coords = ramp["geometry"]["coordinates"]
            upper, lower = (coords[0], coords[-1]) if reverse else (coords[-1], coords[0])
            self.assertTrue(deck.covers(Point(upper)))
            self.assertFalse(deck.covers(Point(lower)))
            self.assertTrue(any(line.covers(Point(upper)) for line in aisles))
