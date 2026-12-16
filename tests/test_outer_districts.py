"""Regression checks for the outer neighbourhoods and their model geometry."""
import unittest

from shapely.geometry import Polygon

from harness.architecture import Model, architecture_catalogs
from harness.context import ROOT, area
from harness.landmark_mkic import mkic_lobe
from harness.landmark_verkiai_manor import verkiai_eastern_office, verkiai_western_office
from harness.landmark_voke_palace import voke_palace


class OuterDistricts(unittest.TestCase):
    def test_sports_sites_keep_their_models_and_views_once(self):
        listed = area('vilnius')['details']
        for old, new in [('balsiai-football', 'balsiai-centre'), ('sauletekis-stadium', 'sauletekis-campus')]:
            a, b = area(old), area(new)
            self.assertNotIn(old, listed)
            self.assertEqual(listed.count(new), 1)
            for key in ('landmarks', 'sports_surfaces', 'graded_sports_surfaces'):
                self.assertEqual(a.get(key), b.get(key))
            def targets(config):
                return [m['target'] for _, entries in architecture_catalogs(config, (ROOT/'configs').joinpath)
                        for m in entries]
            for target in targets(a):
                self.assertEqual(targets(b).count(target), 1)

    def test_library_has_three_separate_roof_heights_and_a_lower_link(self):
        ring = [(-36, 23), (-36, -19), (-18, -32), (-6, -11), (6, -11), (8, -20),
                (33, -29), (47, -10), (38, -3), (19, -3), (19, 7), (28, 8),
                (29, 31), (18, 31), (2, 24), (4, 20), (-5, 16), (-10, 24)]
        model = Model()
        mkic_lobe(model, dict(ring=ring))
        roof = next(p for p in model.parts if p['color'] == '#ece9df')
        self.assertEqual({y for x, y, z in roof['vertices']}, {10.4, 12.8, 15.5})
        boundary = Polygon(ring).buffer(.01)
        for face in roof['faces']:
            xz = [(roof['vertices'][j][0], roof['vertices'][j][2]) for j in face]
            self.assertTrue(boundary.covers(Polygon(xz)))
        self.assertTrue(any(p['kind'] == 'box' and p['center'][1] < 6 for p in model.parts))

    def test_porticos_face_the_same_court(self):
        ring = [(-8, -21), (8, -21), (8, 21), (-8, 21)]
        for recipe, sign in ((verkiai_eastern_office, -1), (verkiai_western_office, 1)):
            model = Model()
            recipe(model, dict(ring=ring, height=9))
            columns = [p for p in model.parts if p['kind'] == 'cylinder' and p['height'] > 5]
            self.assertEqual(len(columns), 4)
            self.assertTrue(all(p['center'][0] * sign > 8 for p in columns))

    def test_belvedere_stands_above_the_outer_wings(self):
        model = Model()
        voke_palace(model, dict(ring=[(-9, -30), (9, -30), (9, 30), (-9, 30),
                                     (-9, 11), (-12.8, 11), (-12.8, -11), (-9, -11)]))
        high = [(x, z) for p in model.parts for x, y, z in p.get('vertices', []) if y > 13]
        self.assertTrue(high)
        self.assertTrue(all(x < 0 and abs(z) < 4.1 for x, z in high))
