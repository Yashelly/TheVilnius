import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

from shapely.geometry import LineString, Point, box, mapping, shape

from harness.context import BuildContext
from harness.land_cover import build_land_cover


class LandCoverTests(unittest.TestCase):
    def test_incomplete_relation_uses_receipted_fallback_or_reports_missing(self):
        bbox = (25.27, 54.68, 25.275, 54.685)
        relation = ET.fromstring('<relation id="123"><member type="way" ref="9" role="outer"/>'
                                 '<tag k="type" v="multipolygon"/><tag k="leisure" v="park"/></relation>')
        polygon = box(25.271, 54.681, 25.274, 54.684)
        with tempfile.TemporaryDirectory() as folder, patch('harness.land_cover.area_document', return_value=({}, {}, {'123': relation})):
            context = BuildContext({'bbox': bbox}, Path(folder), True)
            context.required_cover_ids, context.cover_fallback_eligible_ids = set(), set()
            context.missing_cover_relations, context.used_cover_fallback = [], set()
            context.cover_fallback_relations = {'123': polygon}
            context.cover_fallback_source = {'kind': 'country PBF relation geometry', 'sha256': 'abc'}
            cover, metrics = build_land_cover(context, {'features': []}, {'features': []})
            self.assertEqual(cover['features'][0]['properties']['geometrySource']['sha256'], 'abc')
            self.assertNotIn('missingRelationIds', metrics)
            context.cover_fallback_relations = {}
            context.used_cover_fallback, context.missing_cover_relations = set(), []
            cover, metrics = build_land_cover(context, {'features': []}, {'features': []})
            self.assertEqual(cover['features'], [])
            self.assertEqual(metrics['missingRelationIds'], ['123'])

    def test_overlap_holes_reservations_and_area_budget(self):
        bbox = (25.27, 54.68, 25.275, 54.685)
        nodes, ways = {}, {}

        def rectangle(key, bounds, tags):
            way = ET.Element('way', id=str(key), timestamp='2026-01-01T10:00:00Z')
            for index, coord in enumerate(box(*bounds).exterior.coords):
                ref = f'{key}-{index % 4}'
                nodes[ref] = coord
                ET.SubElement(way, 'nd', ref=ref)
            for k, v in tags.items():
                ET.SubElement(way, 'tag', k=k, v=v)
            ways[str(key)] = way

        grass = (25.2705, 54.6805, 25.2745, 54.6845)
        rectangle(1, grass, {'landcover': 'grass'})
        rectangle(2, (25.2711, 54.6811, 25.2715, 54.6815), {})
        rectangle(3, (25.272, 54.682, 25.2724, 54.6824), {'surface': 'gravel'})
        rectangle(4, bbox, {'leisure': 'park'})
        rectangle(5, bbox, {'amenity': 'parking', 'parking': 'underground', 'surface': 'asphalt'})
        rectangle(6, bbox, {'highway': 'residential', 'junction': 'roundabout', 'surface': 'asphalt'})
        relation = ET.fromstring('<relation id="9"><member type="way" ref="1" role="outer"/>'
                                 '<member type="way" ref="2" role="inner"/><tag k="type" v="multipolygon"/>'
                                 '<tag k="landcover" v="grass"/></relation>')
        footprint = box(25.273, 54.683, 25.2734, 54.6834)
        path = LineString([(25.27, 54.6837), (25.275, 54.6837)])
        buildings = {'features': [{'geometry': mapping(footprint)}]}
        geography = {'features': [{'geometry': mapping(path), 'properties': {'kind': 'path', 'width': 2}}]}
        with tempfile.TemporaryDirectory() as folder, patch('harness.land_cover.area_document', return_value=(
                nodes, ways, {'9': relation})):
            cover, metrics = build_land_cover(BuildContext({'bbox': bbox}, Path(folder)), buildings, geography)
        features = {f['properties']['cover']: shape(f['geometry']) for f in cover['features']}
        self.assertEqual(len(cover['features']), 3)
        self.assertTrue(features['lawn'].covers(Point(25.271, 54.681)))
        self.assertFalse(features['lawn'].covers(Point(25.2713, 54.6813)))
        self.assertFalse(features['lawn'].covers(Point(25.2725, 54.6837)))
        self.assertFalse(features['lawn'].covers(footprint.centroid))
        self.assertTrue(features['gravel'].covers(Point(25.2722, 54.6822)))
        self.assertLess(features['gravel'].intersection(features['lawn']).area, 1e-14)
        self.assertTrue(features['meadow'].covers(Point(25.2713, 54.6813)))
        self.assertEqual(next(f for f in cover['features'] if f['properties']['cover'] == 'meadow')
                         ['properties']['materialStatus'], 'Estimated')
        self.assertAlmostEqual(metrics['unknownAreaM2'], 0, delta=0.2)
        self.assertAlmostEqual(metrics['areaM2'], sum(metrics[k] for k in (
            'mappedCoverAreaM2', 'occupiedAreaM2', 'unknownAreaM2')), delta=0.2)

    def test_self_intersecting_mowing_parcel_is_repaired_and_only_fills_unmapped_ground(self):
        bbox = (25.27, 54.68, 25.275, 54.685)
        rectangle = box(25.271, 54.681, 25.274, 54.684)
        coords = list(rectangle.exterior.coords)
        invalid = [coords[0], coords[2], coords[3], coords[1], coords[0]]
        parcel = {'id': 'vilnius-mowing-1', 'geometry': {'type': 'Polygon', 'coordinates': [invalid]},
                  'properties': {'cover': 'meadow', 'status': 'Derived'}}
        gravel = box(25.2711, 54.6811, 25.2715, 54.6815)
        element = ET.Element('way', id='5')
        record = (element, {'surface': 'gravel'}, (0, 'gravel', 'surface', 'Observed'), gravel)
        with tempfile.TemporaryDirectory() as folder, patch(
                'harness.land_cover._cover_polygons', return_value=[record]), patch(
                'harness.vilnius_lawns.municipal_lawns', return_value=[parcel]):
            context = BuildContext({'bbox': bbox, 'land_cover_source': 'vilnius-mowing'}, folder)
            cover, metrics = build_land_cover(context, {'features': []}, {'features': []})
        self.assertEqual(len(cover['features']), 2)
        meadow = shape(cover['features'][1]['geometry'])
        self.assertTrue(meadow.is_valid)
        self.assertLess(meadow.intersection(gravel).area, 1e-14)
        self.assertGreater(metrics['areaBySourceM2']['Municipal mowing'], 0)
