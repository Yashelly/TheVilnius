import json
import re
import shutil
import struct
import subprocess
import unittest

from shapely.geometry import Polygon, box

from harness.city_classify import (
    ROOF_FELT, ROOF_SHEET, ROOF_TILE, WALL_PALETTES, mapped_color, roof_color, roof_finish, seed_for,
)
from harness.city_massing_encode import Chunk, LAYERS
from harness.city_roofs import Frame, rise_for, roof_mesh
from harness.context import ROOT

FABRIC_JS = ROOT / "game/src/building-fabric.js"
MATERIALS_JS = ROOT / "game/src/fabric-materials.js"


def js_array(source, name):
    match = re.search(rf"const {re.escape(name)} = \[([^\]]*)\]", source)
    return re.findall(r"'(#[0-9a-f]{6})'", match[1])


class PortedRuleTests(unittest.TestCase):
    """The massing colours follow the detail renderer's rule (docs/TILE-PIPELINE.md 11.2)."""

    def test_palettes_match_the_javascript(self):
        fabric = FABRIC_JS.read_text()
        self.assertEqual(js_array(fabric, "tile"), ROOF_TILE)
        self.assertEqual(js_array(fabric, "sheet"), ROOF_SHEET)
        self.assertEqual(js_array(fabric, "felt"), ROOF_FELT)
        materials = MATERIALS_JS.read_text()
        block = materials[materials.index("const palettes = {"):materials.index("};", materials.index("const palettes = {"))]
        parsed = {key.strip("'"): re.findall(r"'(#[0-9a-f]{6})'", values)
                  for key, values in re.findall(r"('?[a-z-]+'?): \[([^\]]*)\]", block)}
        self.assertEqual(parsed, WALL_PALETTES)

    def test_roof_rule_text_is_the_one_ported(self):
        fabric = FABRIC_JS.read_text()
        self.assertIn("finish.roof_material === 'roof_tiles' ? 'tile' : finish.roof_material ? 'metal'", fabric)
        # A newer paired renderer adds shopfront to the tile candidates and accepts a family default.
        shopfront = "shopfront" in WALL_PALETTES
        candidates = "['plaster', 'brick', 'shopfront']" if shopfront else "['plaster', 'brick']"
        self.assertIn(f"(family === 'academic-court' || {candidates}.includes(family) && (seed >>> 12) % 6) ? 'tile' : 'metal'", fabric)
        self.assertEqual("fabric.roof_finish ??" in fabric, shopfront)
        self.assertEqual(roof_finish({}, "shopfront", "gabled", 1 << 12), "tile" if shopfront else "metal")
        self.assertEqual(roof_finish({}, "shopfront", "gabled", 0), "metal")
        props = {"fabric": {"roof_finish": "tile"}}
        self.assertEqual(roof_finish(props, "brick", "flat", 0), "tile" if shopfront else "felt")
        props["finish"] = {"roof_material": "steel"}
        self.assertEqual(roof_finish(props, "brick", "flat", 0), "metal")
        props["roof_plan"] = {"finish": "felt"}
        self.assertEqual(roof_finish(props, "brick", "flat", 0), "felt")
        self.assertIn("palette[(seed >>> 8) % palette.length]", fabric)

    @unittest.skipUnless(shutil.which("node"), "Node.js compares the seed with the JavaScript function.")
    def test_seed_matches_the_javascript(self):
        source = FABRIC_JS.read_text()
        function = source[source.index("function seedFor"):source.index("}\n", source.index("function seedFor")) + 2]
        ids = ["building-osm-way-123456", "building-grpk-77", "ąčę-landmark", "x"]
        script = function + f"console.log(JSON.stringify({json.dumps(ids)}.map(seedFor)));"
        result = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [seed_for(i) for i in ids])

    def test_mapped_colours_win(self):
        self.assertEqual(mapped_color("Red"), "red")
        self.assertIsNone(mapped_color("#abc"))
        self.assertEqual(roof_color({"finish": {"roof_color": "#112233"}}, "brick", "gabled", "a")[0], "#112233")
        colour, finish, status = roof_color({}, "panel", "flat", "a")
        self.assertEqual((finish, status), ("felt", "Synthetic"))
        self.assertIn(colour, ROOF_FELT)


class ProxyRoofTests(unittest.TestCase):
    def test_gable_on_a_rectangle_puts_the_ridge_ends_in_the_ring(self):
        footprint = box(0, 0, 20, 10)
        rings, vertices, faces, eave = roof_mesh(footprint, footprint, "gabled", 12)
        rise = rise_for("gabled", 12, Frame(footprint))
        self.assertAlmostEqual(eave, 12 - rise)
        self.assertEqual(len(rings[0]), 6)  # four corners and two ridge ends
        tops = sorted(round(v[2], 3) for v in vertices)
        self.assertEqual(tops[-2:], [12.0, 12.0])
        self.assertEqual(len(faces), 4)

    def test_flat_roof_is_the_outline_at_height(self):
        footprint = Polygon([(0, 0), (10, 0), (10, 10), (5, 15), (0, 10)])
        rings, vertices, faces, eave = roof_mesh(footprint, footprint, "flat", 9.6)
        self.assertEqual(eave, 9.6)
        self.assertTrue(all(v[2] == 9.6 for v in vertices))
        self.assertEqual(len(faces), 3)

    def test_irregular_hip_rises_along_narrow_wings(self):
        wing = Polygon([(0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)])
        rings, vertices, faces, eave = roof_mesh(wing, wing, "hipped", 12)
        self.assertGreater(max(v[2] for v in vertices), eave + 2)
        self.assertLessEqual(max(v[2] for v in vertices), 12 + 1e-9)

    def test_courtyard_keeps_its_hole_as_a_ring(self):
        court = box(0, 0, 40, 40).difference(box(10, 10, 30, 30))
        rings, vertices, faces, eave = roof_mesh(court, court, "hipped", 15)
        self.assertEqual(len(rings), 2)


class EncodingTests(unittest.TestCase):
    def test_chunk_layout(self):
        chunk = Chunk(3, -5, 2000)
        footprint = box(6500, -9500, 6520, -9490)
        rings, vertices, faces, eave = roof_mesh(footprint, footprint, "gabled", 12)
        chunk.add(rings, vertices, faces, roof_class=1, importance=200, flags=3, base_dm=-12, roof_rgb=(1, 2, 3),
                  wall_rgb=(4, 5, 6), eave=eave)
        data, vertex_count, triangle_count = chunk.encode("m1")
        magic, version, layer, _, column, row, objects, nv, nt, nr = struct.unpack_from("<4sHBBiiIIII", data)
        self.assertEqual((magic, version, layer, column, row, objects), (b"VTMS", 1, LAYERS["m1"], 3, -5, 1))
        self.assertEqual((nv, nt, nr), (vertex_count, triangle_count, 1))
        count, tris, ring_count, roof_class, importance, flags, base = struct.unpack_from("<HHBBBBh", data, 32)
        self.assertEqual((count, tris, ring_count, roof_class, importance, flags, base), (nv, nt, 1, 1, 200, 3, -12))
        leaf_column, leaf_row, night, use = struct.unpack_from("<hhBB", data, 32 + 18)
        self.assertEqual((leaf_column, leaf_row), (-32768, -32768))
        offset = 32 + 28
        self.assertEqual(struct.unpack_from("<H", data, offset)[0], len(rings[0]))
        offset += 2
        offset += -offset % 4
        x, z, y = struct.unpack_from("<hhh", data, offset)
        self.assertEqual((x, z), (round((vertices[0][0] - 7000) * 10), round((vertices[0][1] + 9000) * 10)))
        self.assertEqual(len(data) % 4, 0)


if __name__ == "__main__":
    unittest.main()
