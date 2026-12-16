"""Cross-window checks for broad rural scenes and the Šilo cemetery landmark."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from shapely import transform, unary_union
from shapely.geometry import LineString, Point, box, mapping, shape

from harness.architecture import Model
from harness.buildings import TO_METRIC
from harness.context import BuildContext
from harness.land_cover import _classification, _field_bands, build_land_cover
from harness.landmark_silo import silo_church
from harness.vegetation import _woodland_fill, build_vegetation


class GreenRingTests(unittest.TestCase):
    def test_farmland_is_an_opt_in_estimate(self):
        tags = {'landuse': 'farmland'}
        self.assertIsNone(_classification(tags))
        self.assertEqual(_classification(tags, farmland=True), (5, 'meadow', 'landuse', 'Estimated'))
        self.assertEqual(_classification(dict(tags, surface='gravel'), farmland=True)[1], 'gravel')
        self.assertIsNone(_classification(dict(tags, building='barn'), farmland=True))
        self.assertIsNone(_field_bands(box(0, 0, 48, 220)))
        self.assertIsNone(_field_bands(box(0, 0, 70, 70)))

    def test_field_passes_are_continuous_and_exclude_roads_and_houses(self):
        field = box(25.251, 54.601, 25.258, 54.605)
        building = box(25.253, 54.602, 25.2533, 54.6022)
        road = LineString([(25.251, 54.603), (25.258, 54.603)])
        tags = {'landuse': 'farmland'}
        source = (ET.Element('way', id='5'), tags, _classification(tags, farmland=True), field)
        buildings = {'features': [{'geometry': mapping(building)}]}
        geography = {'features': [{'geometry': mapping(road), 'properties': {'kind': 'road', 'width': 6}}]}
        with tempfile.TemporaryDirectory() as folder, patch(
                'harness.land_cover._cover_polygons', return_value=[source]):
            def render(left, right):
                config = {'bbox': [left, 54.6005, right, 54.6055], 'map_farmland': True}
                cover, stats = build_land_cover(BuildContext(config, Path(folder)), buildings, geography)
                parts = {f['id']: shape(f['geometry']) for f in cover['features']}
                self.assertEqual(len(parts), 2)
                self.assertGreater(stats['areaByClassM2']['lawn'], 0)
                self.assertAlmostEqual(stats['mappedCoverAreaM2'], stats['areaBySourceM2']['OSM'])
                return parts

            whole = render(25.25, 25.259)
            west = render(25.25, 25.254)
            east = render(25.254, 25.259)
            for key, polygon in whole.items():
                # Splitting a long straight line before inverse projection adds a
                # vertex. Compare edges in metres, including every interior ring.
                self.assertTrue(all(g.is_valid for g in (polygon, west[key], east[key])))
                metric = transform(polygon, TO_METRIC, interleaved=False)
                other = unary_union([transform(p, TO_METRIC, interleaved=False).buffer(0)
                                     for p in (west[key], east[key])])
                self.assertLess(metric.symmetric_difference(other).area, .05)
                self.assertLess(other.difference(metric.buffer(.02)).area, 1e-6)
                self.assertLess(metric.difference(other.buffer(.02)).area, 1e-6)
                self.assertFalse(polygon.contains(Point(25.2531, 54.6021)))
                self.assertLess(polygon.intersection(road).length, 1e-10)
            self.assertLess(whole['osm-way-5-cover'].intersection(whole['osm-way-5-cover-rows']).area, 1e-13)

    def test_low_density_woodland_is_a_stable_subset(self):
        geometry = box(25.25, 54.601, 25.253, 54.603)
        cover = {'features': [dict(id='wood', geometry=mapping(geometry), properties={'cover': 'woodland'})]}
        full = {row['id']: row for row in _woodland_fill(cover, [])}
        thin = list(_woodland_fill(cover, [], stride=2))
        self.assertTrue(0 < len(thin) < len(full))
        self.assertTrue(all(full[r['id']] == r for r in thin))
        with tempfile.TemporaryDirectory() as folder:
            context = BuildContext({'woodland_stride': 0, 'bbox': list(geometry.bounds)}, folder)
            with self.assertRaisesRegex(ValueError, 'stride'):
                build_vegetation(context, {'features': []}, {'features': []}, cover)

    def test_belfry_rises_over_the_projecting_entrance(self):
        ring = [(-6.6, -4.1), (4.4, -6.6), (6.6, 2.8), (3.3, 3.6), (3.7, 5.6),
                (-2.2, 6.9), (-2.6, 5.3), (-4.4, 5.7)]
        for outline in (ring, ring[::-1]):
            model = Model()
            silo_church(model, dict(ring=outline))
            peak = [(x, z) for p in model.parts for x, y, z in p.get('vertices', []) if y > 14]
            self.assertEqual(len(peak), 4)
            self.assertTrue(all(abs(x) < 1 and 3 < z < 5 for x, z in peak))
