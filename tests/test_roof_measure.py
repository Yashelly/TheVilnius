# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from math import cos, radians

import numpy as np
from shapely import contains_xy
from shapely.affinity import affine_transform, rotate, translate
from shapely.geometry import box, mapping

from scripts.roof_measure import _muted_lids, measure_roof


class FixtureColour(unittest.TestCase):
    def test_only_roof_toned_lids_are_muted(self):
        image = np.full((100, 100, 3), 130, np.uint8)
        image[36:44, 26:34] = 220
        image[36:44, 66:74] = 52
        rows = [[x, 2, 1.4, 1, 40] for x in (-4, 0, 4)]
        roof = box(0, 0, 100, 100)
        self.assertEqual(_muted_lids(roof, image, [125, 130, 135], rows), [1])
        image[39:41, 49:51] = 220
        self.assertEqual(_muted_lids(roof, image, [125, 130, 135], rows), [])


def home(pixels, origin_lat=54.7):
    mx = 111320 * cos(radians(origin_lat))
    geometry = affine_transform(pixels, (.2 / mx, 0, 0, -.2 / 111132, 25.24, 54.73))
    return dict(geometry=mapping(geometry), properties=dict(fabric=dict(roof="flat"), floors=5))


def image(pixels, centres=(), *, dx=7, dy=-5, shade=True):
    """Render a bright parapet and optional equipment on a neutral synthetic roof."""
    rgb = np.full((230, 280, 3), 15, dtype=np.uint8)
    y, x = np.mgrid[:230, :280] + .5
    roof = translate(pixels, dx, dy)
    rgb[contains_xy(roof, x, y)] = 220
    rgb[contains_xy(roof.buffer(-3), x, y)] = (130, 140, 155)
    for x, y in centres:
        x, y = x + dx, y + dy
        if shade:
            rgb[y-5:y-1, x-5:x+1] = 45
        rgb[y-2:y+3, x-4:x+4] = 235
    return rgb


def paired_image(*, broken=False, stray=False, shadow=True):
    """Two copies of the same four lids, with the second row in low contrast."""
    pixels = box(64, 64, 204, 154)
    strong = [(x, 98) for x in (87, 112, 149, 174)]
    faint = [(x, 119) for x in (87, 112, 149, 174)]
    if broken:
        faint[-1] = (165, 119)
    rgb = image(pixels, strong + (faint if shadow else []), dx=0, dy=0)
    for x, y in faint:
        rgb[y-2:y+3, x-4:x+4] = 163
    if stray:
        # A bright end on a faint raised edge, with a much longer shadow.
        rgb[77:97, 124:128] = 45
        rgb[77:97, 130:133] = 162
        rgb[95:100, 128:136] = 235
    return pixels, rgb


def dark_lids(pixels, centres, dim):
    """Keep shadows but give selected lids the same colour as the roof."""
    rgb = image(pixels, centres, dx=0, dy=0)
    for x, y in dim:
        rgb[y-2:y+3, x-4:x+4] = (130, 140, 155)
    return rgb


class RoofMeasure(unittest.TestCase):
    pixels = box(64, 64, 204, 154)
    centres = [(x, y) for y in (91, 121) for x in (90, 114, 138)]

    def test_distinctive_bright_rim_confirms_a_low_contrast_roof(self):
        for bottom in (121, 147):
            centres = [(x, y) for y in (91, bottom) for x in (90, 114, 138)]
            rgb = image(self.pixels, centres)
            rgb[rgb[:, :, 0] == 15] = 122
            rgb[rgb[:, :, 0] == 220] = 175
            result = measure_roof(home(self.pixels), self.pixels, rgb)
            self.assertEqual(result["offset_px"], [7, -5])
            self.assertIn("parapet", result["reason"])
            self.assertEqual(len(result["fixtures"]), 6 if bottom == 121 else 0)
            # Remove the bright edge without changing the deck or equipment.
            rgb[rgb[:, :, 0] == 175] = 140
            self.assertEqual(measure_roof(home(self.pixels), self.pixels, rgb)["status"], "rejected")

    def test_perpendicular_wings_require_compact_equipment_shadows(self):
        pixels = box(50, 65, 215, 100).union(box(50, 65, 90, 183))
        centres = [(x, 84) for x in (66, 90, 114, 138, 162, 186)] + [(69, y) for y in (105, 130, 155)]
        for shade in (True, False):
            result = measure_roof(home(pixels), pixels, image(pixels, centres, shade=shade))
            self.assertEqual(len(result["fixtures"]), 9 if shade else 0)
            self.assertTrue(all(row[-1] == 0 for row in result["fixtures"]))

    def test_only_an_unsupported_isolated_highlight_can_be_removed(self):
        pixels = self.pixels
        rgb = image(pixels, self.centres + [(188, 91)], dx=0, dy=0)
        self.assertEqual(measure_roof(home(pixels), pixels, rgb)["fixtures"], [])
        # A long dark strip under the stray highlight fails the compact shadow check.
        rgb[81:90, 180:198] = 45
        result = measure_roof(home(pixels), pixels, rgb)
        self.assertEqual(len(result["fixtures"]), 6)
        self.assertTrue(all(row[0] < 2 for row in result["fixtures"]))

    def test_alignment_and_pixel_centres_use_scene_axes_and_scale(self):
        pixels = self.pixels
        rgb = image(pixels, self.centres)
        rgb.flags.writeable = False
        result = measure_roof(home(pixels), pixels, rgb)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["offset_px"], [7, -5])
        self.assertEqual(result["median_rgb"], [130, 140, 155])
        self.assertEqual(result["color"], "#8b8d91")
        self.assertGreater(result["share"], .9)
        self.assertEqual(result["fixtures"],
                         [[x, y, 1.6, 1., 0.] for y in (3.5, -2.5) for x in (-8.8, -4., .8)])

    def test_oblique_outline_and_non_default_scene_origin(self):
        pixels = rotate(self.pixels, 15)
        result = measure_roof(home(pixels, 52), pixels, image(pixels, self.centres, dx=-15, dy=11),
                              origin_lat=52)
        self.assertEqual(result["offset_px"], [-15, 11])
        self.assertEqual(len(result["fixtures"]), 6)
        self.assertTrue(all(angle == -15 for *_, angle in result["fixtures"]))

    def test_courtyard_reflections_and_close_pairs(self):
        pixels = self.pixels.difference(box(151, 88, 183, 125))
        centres = [(x, y) for y in (91, 121) for x in (90, 100, 124)]
        rgb = image(pixels, centres + [(161, 98), (170, 114)])
        result = measure_roof(home(pixels), pixels, rgb)
        fixtures = result["fixtures"]
        self.assertEqual(len(fixtures), 6)
        self.assertLess(fixtures[0][2], 1.6)
        self.assertEqual(fixtures[2][2], 1.6)
        outline = affine_transform(pixels, (.2, 0, 0, -.2, -26.8, 21.8))
        previous = []
        for x, y, w, d, angle in fixtures:
            unit = rotate(box(x-w/2, y-d/2, x+w/2, y+d/2), angle)
            self.assertTrue(outline.contains(unit))
            self.assertGreaterEqual(outline.boundary.distance(unit), .4)
            self.assertTrue(all(unit.distance(other) >= .75 for other in previous))
            previous.append(unit)

    def test_unreliable_layout_does_not_invalidate_colour(self):
        pixels = self.pixels
        for rgb in (image(pixels, self.centres, shade=False), image(pixels, self.centres[:4]),
                    image(pixels, self.centres + [(188, 91)])):
            result = measure_roof(home(pixels), pixels, rgb)
            self.assertEqual(result["status"], "accepted")
            self.assertEqual(result["fixtures"], [])
        tilted = rotate(pixels, 15)
        crowded = [(x, y) for y in (91, 121) for x in (90, 100, 124)]
        result = measure_roof(home(tilted), tilted, image(tilted, crowded))
        self.assertEqual(result["fixtures"], [])

    def test_repeated_sections_recover_dim_lids_and_remove_a_parapet_tip(self):
        expected = [[x, y, 1.6, 1., 0.] for y in (2.1, -2.1) for x in (-9.4, -4.4, 3., 8.)]
        for stray in (False, True):
            with self.subTest(stray=stray):
                pixels, rgb = paired_image(stray=stray)
                result = measure_roof(home(pixels), pixels, rgb)
                self.assertEqual(result["fixtures"], expected)

    def test_low_contrast_needs_both_repetition_and_consistent_shadows(self):
        pixels, mixed = paired_image()
        # Reverse the horizontal direction of one shadow.
        mixed[114:117, 169:175] = (130, 140, 155)
        mixed[117, 169] = (130, 140, 155)
        mixed[114:117, 174:180] = 45
        for rgb in (mixed, paired_image(broken=True)[1], paired_image(shadow=False)[1]):
            result = measure_roof(home(pixels), pixels, rgb)
            self.assertEqual(result["status"], "accepted")
            self.assertEqual(result["fixtures"], [])

    def test_missing_highlights_need_repeated_shadows_with_room_at_the_edge(self):
        centres = [(x, y) for y in (90, 116) for x in (82, 101, 120, 146, 165, 184)]
        dim = [(82, 90), (120, 116)]
        feature = home(self.pixels)
        rgb = dark_lids(self.pixels, centres, dim)
        result = measure_roof(feature, self.pixels, rgb)
        self.assertEqual(len(result["fixtures"]), 12)
        self.assertEqual(result["fixtures"][-2:], [[-10.4, 3.7, 1.6, 1., 0.], [-2.8, -1.5, 1.6, 1., 0.]])
        for absent in (dim[:1], dim):
            rgb = image(self.pixels, [p for p in centres if p not in absent], dx=0, dy=0)
            self.assertEqual(len(measure_roof(feature, self.pixels, rgb)["fixtures"]), 12 - len(absent))
        # A single shadow or a pair near the parapet cannot establish a layout.
        rgb = dark_lids(self.pixels, centres, dim[:1])
        self.assertEqual(len(measure_roof(feature, self.pixels, rgb)["fixtures"]), 11)
        nearer = box(70, 64, 204, 154)
        rgb = dark_lids(nearer, centres, dim)
        self.assertEqual(len(measure_roof(home(nearer), nearer, rgb)["fixtures"]), 10)

    def test_matching_shadow_shapes_must_continue_a_measured_row(self):
        strong = [(96, 87), (125, 88), (146, 88), (166, 92), (166, 112), (165, 130)]
        for end, count in ((127, 9), (135, 6)):
            dim = [(96, 107), (96, end), (117, 114)]
            rgb = dark_lids(self.pixels, strong + dim, dim)
            result = measure_roof(home(self.pixels), self.pixels, rgb)
            self.assertEqual(len(result["fixtures"]), count)

    def test_weak_ambiguous_and_mixed_surfaces_are_rejected(self):
        pixels = self.pixels
        rgb = image(pixels)
        rgb[70:137, 82:140] = (96, 95, 98)
        result = measure_roof(home(pixels), pixels, rgb)
        self.assertEqual(result["status"], "rejected")
        self.assertIn("Mixed", result["reason"])
        small = box(105, 80, 145, 140)
        repeated = np.maximum(image(small, dx=32), image(small, dx=-32))
        for sample in (repeated, np.zeros_like(repeated)):
            result = measure_roof(home(small), small, sample)
            self.assertEqual(result["status"], "rejected")
            self.assertIn("ambiguous", result["reason"])

    def test_invalid_images_coverage_geometry_and_metadata(self):
        pixels = self.pixels
        rgb = image(pixels)
        feature = home(pixels)
        for outline, sample in ((pixels, rgb.astype(float)), (pixels, rgb[:, :, 0]), (pixels, rgb[:, :190]),
                                (box(60, 60, 210, 160), rgb), (box(3, 5, 3, 6), rgb)):
            self.assertEqual(measure_roof(feature, outline, sample)["status"], "rejected")
        for props in (dict(roof_shape="gabled"), dict(floors=True), dict(floors=0), dict(fabric={}),
                      dict(fabric="panel"), dict(activity={"addresses": [{"label": []}]}),
                      dict(activity={"addresses": [{"label": "A"}, {"label": "B"}]})):
            item = home(pixels)
            item["properties"].update(props)
            self.assertEqual(measure_roof(item, pixels, rgb)["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
