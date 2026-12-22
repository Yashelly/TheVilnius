# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from copy import deepcopy
from math import cos, radians

import numpy as np
from shapely import contains_xy
from shapely.affinity import affine_transform, rotate, translate
from shapely.geometry import Polygon, box, mapping

from scripts.roof_housings import measure_housings
from scripts.roof_measure import measure_roof


def sample(*, count=2, rims=True, shadow=True, filled=False, angle=0, courtyard=False):
    """Project repeated facade bays with optional raised rims and cast shadows."""
    centres = [100 + 80*i for i in range(count)]
    width = centres[-1] + 100
    pixels = box(55, 110, width-55, 198)
    for x in centres:
        pixels = pixels.union(box(x-11, 86, x+11, 113))
    if courtyard:
        pixels = pixels.difference(box(96, 116, 104, 127))
    y, x = np.mgrid[:280, :width] + .5
    rgb = np.full((280, width, 3), 34, dtype=np.uint8)

    def tilted(poly):
        return rotate(poly, angle, origin=(width/2, 140))

    def paint(poly, value):
        rgb[contains_xy(translate(tilted(poly), 7, -5), x, y)] = value

    paint(pixels, 224)
    paint(pixels.buffer(-2), (130, 140, 155))
    for cx in centres:
        if shadow:
            paint(box(cx-18, 111, cx-8, 136), 49)
        if rims:
            housing = box(cx-9, 87, cx+9, 137)
            paint(housing, 225)
            if not filled:
                paint(housing.buffer(-2), 128)
    pixels = tilted(pixels)
    mx = 111320 * cos(radians(54.7))
    geometry = affine_transform(pixels, (.2 / mx, 0, 0, -.2 / 111132, 25.24, 54.73))
    feature = dict(geometry=mapping(geometry), properties=dict(fabric=dict(roof="flat"), floors=9))
    reading = dict(status="accepted", offset_px=[7, -5], fixtures=[], median_rgb=[130, 140, 155])
    return feature, pixels, rgb, reading


class RoofHousings(unittest.TestCase):
    def test_alignment_and_raised_rims_do_not_require_small_fixtures(self):
        feature, pixels, rgb, _ = sample()
        rgb.flags.writeable = False
        reading = measure_roof(feature, pixels, rgb)
        self.assertEqual(reading["fixtures"], [])
        before = deepcopy(reading)
        rows = measure_housings(feature, pixels, rgb, reading)
        self.assertEqual(reading, before)
        self.assertEqual(rows, [[-8., 6.1, 9., 2.8, -90.], [8., 6.1, 9., 2.8, -90.]])
        self.assertEqual(json.loads(json.dumps(rows, allow_nan=False)), rows)
        reversed_ring = Polygon(list(pixels.exterior.coords)[::-1])
        self.assertEqual(measure_housings(feature, reversed_ring, rgb, reading), rows)

    def test_visible_roof_returns_without_cast_shadows_are_not_raised(self):
        for options in (dict(shadow=False), dict(rims=False), dict(filled=True)):
            with self.subTest(options=options):
                self.assertEqual(measure_housings(*sample(**options)), [])
        feature, pixels, rgb, reading = sample(shadow=False)
        # A small nearby lid's shadow does not establish a raised wall.
        rgb[113:118, 90:96] = 45
        self.assertEqual(measure_housings(feature, pixels, rgb, reading), [])

    def test_rounding_preserves_the_margin_on_rotated_roofs(self):
        feature, pixels, rgb, reading = sample(angle=21)
        rows = measure_housings(feature, pixels, rgb, reading)
        self.assertEqual(len(rows), 2)
        left, top, right, bottom = pixels.bounds
        outline = affine_transform(pixels, (.2, 0, 0, -.2, -.1*(left+right), .1*(top+bottom)))
        for x, y, w, d, angle in rows:
            self.assertEqual(angle, 69.)
            self.assertTrue(2 <= d <= 5 and 4 <= w <= 12 and w >= d)
            rect = rotate(box(x-w/2, y-d/2, x+w/2, y+d/2), angle)
            self.assertTrue(outline.contains(rect))
            self.assertGreaterEqual(outline.boundary.distance(rect), .4)

    def test_fixture_conflict_and_courtyard_only_exclude_the_affected_housing(self):
        expected = [[8., 6.1, 9., 2.8, -90.]]
        self.assertEqual(measure_housings(*sample(courtyard=True)), expected)
        feature, pixels, rgb, reading = sample()
        for x in (-8., -5.4):
            reading["fixtures"] = [[x, 6., 1., 1., 0.]]
            self.assertEqual(measure_housings(feature, pixels, rgb, reading), expected)
        reading["fixtures"] = [[-5.3, 6., 1., 1., 0.]]
        self.assertEqual(len(measure_housings(feature, pixels, rgb, reading)), 2)

    def test_size_limit_and_incompatible_observations(self):
        self.assertEqual(len(measure_housings(*sample(count=8))), 8)
        self.assertEqual(measure_housings(*sample(count=9)), [])
        feature, pixels, rgb, reading = sample()
        for change in (dict(status="rejected"), dict(offset_px=[-200, 30]), dict(median_rgb=[]),
                       dict(fixtures=[[0., 0., 1., float("nan"), 0.]])):
            self.assertEqual(measure_housings(feature, pixels, rgb, dict(reading, **change)), [])
        self.assertEqual(measure_housings(feature, pixels, rgb, reading, origin_lat=51), [])
        self.assertEqual(measure_housings(feature, pixels, rgb[:, :, 0], reading), [])
        feature["properties"]["roof_shape"] = "gabled"
        self.assertEqual(measure_housings(feature, pixels, rgb, reading), [])
