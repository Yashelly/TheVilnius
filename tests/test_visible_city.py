import unittest

from harness.street_art import compile_wall
from harness.visible_power import _tower, _stack
from harness.architecture import Model
from harness.scene_tiles import split_feature, merge_feature


class AssemblyTest(unittest.TestCase):
    def test_only_dated_inventory_in_the_cleared_site_is_removed(self):
        from harness.visible_sites import clear_tree_inventory
        site = {"geometry": {"type": "Polygon", "coordinates": [
            [[0,0],[4,0],[4,4],[0,4],[0,0]], [[1,1],[1,3],[3,3],[3,1],[1,1]]]}}
        trees = [dict(id=str(n), geometry=dict(type="Point", coordinates=[x,2]),
                      properties=dict(kind="tree", inventoryId=n if n else None))
                 for n,x in enumerate([2,2,4,5])]
        scene = {"vegetation": {"features": trees}}
        self.assertEqual(clear_tree_inventory(scene, site), {"1"})
        self.assertEqual([v["id"] for v in trees], ["0","2","3"])


    def test_existing_owner_cannot_mask_a_missing_model(self):
        from pathlib import Path
        from harness.visible_city import read, validate_targets
        path = Path(__file__).resolve().parents[1] / "configs/vilnius-visible-monuments.json"
        targets = {v["target"]: True for v in read(path)}
        validate_targets({"monuments": path}, ["monuments"], targets, targets)
        with self.assertRaisesRegex(ValueError, "Unresolved monuments"):
            validate_targets({"monuments": path}, ["monuments"], targets, {})


class WallTest(unittest.TestCase):
    def setUp(self):
        self.wall = dict(target="b", edge=0, count=1, anchors=[[25.,54.], [25.001,54.]],
                         sill_m=.6, top_fraction=.8, drawing=[["#ffff00",0,[[0,0],[100,0],[100,100],[0,100]]]])
        self.feature = dict(type="Feature",id="b",geometry=dict(type="Polygon",coordinates=[
            self.wall['anchors']+[[25.001,53.999],[25.,53.999],[25.,54.]]]),properties={"height_m":12})

    def test_outward_surface_and_property_round_trip(self):
        panel,view=compile_wall(self.feature,self.wall,[25,54])
        self.assertAlmostEqual(view["width"],65.4,delta=.2)
        for x,y,z in panel['parts'][0]['vertices']:
            self.assertLess(z,0)
            self.assertGreaterEqual(y,.6)
            self.assertLessEqual(y,9.6)
        self.feature["properties"].update(wall_art=panel,wall_art_record=dict(name="Painting"))
        render,rest=split_feature("buildings",self.feature)
        self.assertIn("wall_art",render["properties"])
        self.assertNotIn("wall_art_record",render["properties"])
        self.assertEqual(self.feature,merge_feature(render,rest))

    def test_refuse_shifted_face_or_paint_above_roof(self):
        for change in (dict(edge=1),dict(count=0),dict(top_fraction=1.5)):
            with self.assertRaises(ValueError):
                compile_wall(self.feature,dict(self.wall,**change),[25,54])

    def test_industrial_envelopes(self):
        for fn,height,radius in ((_stack,150,7),(_tower,72,32)):
            model=Model()
            fn(model,height,radius)
            self.assertTrue(model.parts)
            self.assertTrue(all(p['kind'] in {'mesh','beam','cylinder'} for p in model.parts))
            self.assertLess(max(p['center'][1]+p['height']/2 for p in model.parts if p['kind']=='cylinder'),height+.1)
