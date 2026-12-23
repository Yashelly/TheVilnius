import json
import math
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from shapely.geometry import Point, shape

from harness import scene_tiles as tiles
from harness.context import ROOT

LIVE_WEST = ROOT / "generated/west/scene.json"
FROZEN_PILOT = ROOT / "output/performance/frozen/generated/pilot/scene.json"
WEST = ROOT / "output/performance/frozen/generated/west/scene.json"
# game/src files not checked by the generator property grep, with the reason.
GENERATOR_IGNORE = {
    "fountains.js": "reads the whole scene-level fountain collection, independent of streamed tile properties",
    "hydrography.js": "reads the scene-level hydrography layer, which the manifest passes through whole",
    "object-inspection.js": "inspector; reads the merged render + properties record",
    "selection-label.js": "UI selection label; reads the merged render + properties record",
    "main.js": "inspector and UI; reads the merged render + properties record",
    "tiles.js": "loader; merges properties files and reads v1 scenes",
    "street-atlas.js": "v2 atlas path",
    "inventory.js": "inspector",
    # Traffic flow: reuses p for lane parts, so the grep cannot tell its property reads apart. Its road keys
    # (maxspeed, maxspeed:forward/backward, motorDirections) are allow-listed, and kind=road keeps name and
    # osmId for its junction key (ROAD_IDENTITY_KINDS).
    "road-flow.js": "p is reused for lane parts; road keys reviewed by hand",
    # GPU upload helpers: `properties` there is three's WebGLProperties record of a texture (__webglTexture,
    # __version), not a feature. The module reads no scene data.
    "gpu-upload.js": "uploads textures and buffers; reads three's renderer.properties, not feature properties",
}
# (file, name) pairs the grep matches that are not feature properties.
PROPERTY_FALSE_POSITIVES = {
    ("fleet-demo.js", "family"): "p is a fleet palette entry in fleet.palette.forEach(p => ...)",
    ("tile-build.js", "role"): "scene.hydrography layer (manifest passthrough), not a tiled section",
    ("tile-build.js", "underground"): "scene.hydrography layer (manifest passthrough), not a tiled section",
    # Airfield masts create these light sources at runtime in airfield-objects.js, after tile loading.
    **{(name, key): "runtime mastPools lamp"
       for name in ("flight-apron.js", "street-lighting.js")
       for key in ("poolOnly", "poolAhead", "poolRadius", "poolStrength")},
    **{("flight-apron.js", key): "p is a practiceMastPools result"
       for key in ("x", "z", "radius", "strength")},
}
ORIGIN = [25.0, 54.0]
FRAME = tiles.Frame(ORIGIN)


def destructured_properties(source):
    # A destructuring assignment from feature.properties.fabric reads the named children of fabric.
    for fields, parent in re.findall(r"\{([^{}]*)\}\s*=\s*[\w.]*properties\b(?:\??\.(\w+))?", source):
        for field in fields.split(","):
            key = field.split(":")[0].strip()
            if key:
                yield (parent, key) if parent else (key, "")


def at(x, z):
    return list(FRAME.unproject(x, z))


def feature(fid, geometry, **props):
    return {"type": "Feature", "id": fid, "geometry": geometry, "properties": props}


def line(*points, **props):
    return {"type": "LineString", "coordinates": [at(*p) for p in points]}


def square(x0, z0, x1, z1):
    ring = [at(x0, z0), at(x1, z0), at(x1, z1), at(x0, z1), at(x0, z0)]
    return {"type": "Polygon", "coordinates": [ring]}


def point(x, z):
    return {"type": "Point", "coordinates": at(x, z)}


def synthetic():
    west, north = at(-50, -50)
    east, south = at(1450, 950)
    rows, columns = 21, 31
    terrain = dict(bbox=[west, south, east, north], rows=rows, columns=columns, datum="test", source="synthetic",
                   elevations=[100 + 0.37 * c + 0.11 * r * r + (c * r % 7) * 0.05 for r in range(rows) for c in range(columns)])
    buildings = [
        feature("b-centroid-1", square(480, 100, 560, 160), height_m=10, height_status="Observed", height_method="m",
                name="Spanning house", fabric={"family": "brick", "context": "x"}, footprint_area_m2=4800),
        feature("b-roof", square(1100, 100, 1120, 120), height_m=8, height_status="Estimated", height_method="m"),
        feature("b-arch", square(200, 700, 220, 720), height_m=8, height_status="Estimated", height_method="m"),
    ]
    geography = [
        feature("road-a", line((100, 100), (900, 100)), kind="road", highway="primary", width=8, maxspeed="50",
                name="A street", osmId=11,
                sourceUrl="https://example.org/a", attribution="OSM", sourceTimestamp="2026-01-01"),
        feature("road-b", line((900, 100), (900, 400)), kind="road", highway="secondary"),
        feature("road-near", line((520, 120), (540, 120)), kind="road"),
        feature("path-near", line((505, 20), (505, 35)), kind="path", highway="footway"),
        feature("path-far", line((700, 300), (720, 300)), kind="path", name="Far path", osmId=12),
        feature("deck", line((1300, 600), (1320, 600)), kind="bridge", structure="centerline", name="Deck bridge",
                deck_axis=[at(1300, 600), at(1320, 600)]),
        feature("deck-way", line((800, 600), (1300, 600)), kind="path", deck_outline_id="deck"),
        feature("deck-stair", line((100, 900), (1300, 610)), kind="path", highway="steps",
                deck_stair={"target": "deck", "top_at_start": False, "steps": 10}),
        feature("deck-outline", square(1290, 590, 1330, 610), kind="bridge", structure="deck-outline",
                name="Deck bridge"),
        feature("named-centerline", line((1310, 495), (1310, 640)), kind="bridge", structure="centerline",
                name="Deck bridge"),  # first vertex in tile (2, 0), within 50 m of the outline
        feature("far-namesake", line((400, 800), (420, 800)), kind="bridge", structure="centerline",
                name="Deck bridge"),  # same name 900 m away: not part of the deck group
        feature("ramp", line((100, 400), (1110, 110)), kind="road",
                roof_access={"target": "b-roof", "descending": False, "level": 1}),
        feature("memorial", point(700, 900), kind="memorial", name="Not a bridge"),
        feature("osm-way-77-bridge-0", square(1290, 640, 1330, 660), kind="bridge", structure="deck-outline",
                name="Railing bridge"),
        feature("osm-way-78-bridge-0", square(980, 300, 1020, 320), kind="bridge", structure="deck-outline",
                name="Border bridge"),
        feature("tree-geo", point(10, 10), kind="tree", species="Tilia"),
        feature("regulated", point(20, 20), kind="regulated", code="X"),
    ]
    vegetation = [feature("tree-1", point(499.9, 10), kind="tree", form="broad", height_m=9, species="Acer",
                          sourceUrl="https://example.org/t", leafType="broadleaved")]
    land_cover = [feature("lc-span", square(400, 400, 600, 450), cover="grass", sourceUrl="https://example.org/lc"),
                  feature("lc-touch", square(0, 0, 500, 40), cover="sand")]
    architecture = [
        {"target": "b-arch", "origin": at(950, 700), "parts": [{"kind": "box", "center": [0, 1, 0], "size": [1, 2, 1],
                                                               "color": "#fff"}], "name": "Remote spec",
         "sources": ["s"], "evidence": "e"},
        {"target": "memorial", "origin": at(700, 900), "parts": [], "name": "Sculpture",
         "monument_deck": "deck-outline", "monument": {"observed": 1}},
    ]
    head = {"bearing": 90, "kelvin": 3000, "role": "roadway"}
    lamps = [
        feature("lamp-rail", point(990, 650), kind="street_lighting", style="railing", height=1.0, heads=[head],
                streetBearing=0, bridgeOutline=77, designation="INDIVTILT", positionEvidence="Observed",
                constructionId="c-1"),
        feature("lamp-in-deck", point(1010, 310), kind="street_lighting", style="pendant", height=8, heads=[head],
                streetBearing=0, positionEvidence="Observed"),
        feature("lamp-edge", point(1010, 100), kind="street_lighting", style="bowl", height=8,
                heads=[dict(head, mountHeight=7.5)], streetBearing=0, material="steel", heightEvidence="Estimated"),
        feature("lamp-far", point(1400, 900), kind="street_lighting", style="unresolved-mount", height=8, heads=[],
                streetBearing=0, buildingConflict="b-x"),
    ]
    return dict(version=1, title="Synthetic", bbox=[west, south, east, north],
                street_lighting={"type": "FeatureCollection", "version": 1, "features": lamps},
                buildings={"type": "FeatureCollection", "features": buildings},
                geography={"type": "FeatureCollection", "features": geography},
                vegetation={"type": "FeatureCollection", "features": vegetation},
                land_cover={"type": "FeatureCollection", "features": land_cover},
                architecture=architecture, terrain=terrain, sources=[{"url": "https://example.org"}],
                landmarks=[{"id": "l"}], metrics={"m": 1}, monument_views=[{"id": "mv", "monument_deck": "deck-outline"}])


def export(scene, directory, origin=ORIGIN):
    return tiles.export([tiles.Source(scene, 0, scene["title"])], directory, origin)


def by_feature(directory):
    manifest, loaded = tiles.load_bundle(directory)
    where, context = {}, {}
    for entry, render, _ in loaded:
        cell = (entry["column"], entry["row"])
        for section in tiles.FEATURE_SECTIONS:
            records = render.get(section) or []
            if section in tiles.MERGED_SECTIONS:
                records = records["members"] if records else []
            for f in records:
                where.setdefault(f["id"], []).append(cell)
        for spec in render["architecture"]:
            where.setdefault("spec:" + spec["target"], []).append(cell)
        context[cell] = {f["id"] for f in render["context"]}
    return manifest, loaded, where, context


class AllowList(unittest.TestCase):
    def test_nested_aliases_still_require_the_exact_render_key(self):
        source = """const {height_m: height} = feature.properties;
                    const {entrance_walks: rows, missing} = feature.properties.fabric;"""
        self.assertEqual(list(destructured_properties(source)),
                         [("height_m", ""), ("fabric", "entrance_walks"), ("fabric", "missing")])
        tree = tiles.ALLOW_TREES["buildings"]["fabric"]
        self.assertIn("entrance_walks", tree)
        self.assertNotIn("missing", tree)

    def test_matches_research_allowlist(self):
        research = json.loads((ROOT / "docs/evidence/performance/render-allowlist.json").read_text())["render_allowlist"]
        clean = lambda items: {re.sub(r"\s*\(.*\)$", "", item) for item in items}
        for section in ("buildings", "geography", "vegetation", "land_cover", "street_lighting", "outdoor_advertising"):
            expected = clean(research[section]["properties"]) - {"name", "osmId"}  # conditional per kind
            self.assertEqual(set(tiles.RENDER_ALLOWLIST[section]), expected, section)
            self.assertTrue(set(research[section].get("top", [])) <= set(tiles.FEATURE_TOP), section)
        self.assertEqual(set(tiles.RENDER_ALLOWLIST["architecture"]), set(research["architecture"]))

    def test_generators_read_only_allowed_properties(self):
        """Every feature property a generator reads must be in the render allow-list (or documented here)."""
        allowed = {}
        for tree in tiles.ALLOW_TREES.values():
            for key, rule in tree.items():
                if isinstance(allowed.get(key), dict) and isinstance(rule, dict):
                    allowed[key] = {**allowed[key], **rule}
                elif allowed.get(key) is not True:
                    allowed[key] = rule
        allowed.update(name=True, order=True)  # name: NAMED_KINDS/NAMED_STRUCTURES; order: written by the exporter
        methods = {"map", "length", "some", "filter", "forEach", "find", "flat", "includes", "slice", "join",
                   "every", "reduce", "flatMap", "at"}
        reads = set()
        for path in sorted((ROOT / "game/src").glob("*.js")):
            if path.name in GENERATOR_IGNORE:
                continue
            source = path.read_text()
            if path.name == "fabric-materials.js":
                # Only this selection-card function reads the reassembled inspection record.
                source = re.sub(r"^export function factRows\(properties\) \{.*?^\}", "", source, flags=re.M | re.S)
            # renderer.properties is three's WebGLProperties (internal GPU state), not feature properties.
            chains = re.findall(r"(?<!renderer\.)properties\??\.(\w+)(?:\??\.(\w+))?", source)
            if re.search(r"\bp\s*=\s*[\w.]*properties\b", source):  # files that alias properties as p
                chains += re.findall(r"(?<![\w.])p\??\.(\w+)(?:\??\.(\w+))?", source)
            chains.extend(destructured_properties(source))
            for root, child in chains:
                reads.add((path.name, root, child if child not in methods else ""))
        missing = []
        for name, root, child in sorted(reads):
            if (name, root) in PROPERTY_FALSE_POSITIVES:
                continue
            rule = allowed.get(root)
            if rule is None or (isinstance(rule, dict) and child and child not in rule):
                missing.append(f"{name}: {root}{'.' + child if child else ''}")
        self.assertEqual(missing, [], "generator reads a property the render allow-list drops")

    def test_split_merge_nested(self):
        props = {"fabric": {"family": "a", "context": "b"}, "finish": {}, "roof_plan": {"evidence": "x"},
                 "name": "n", "height_m": 3}
        render, rest = tiles.split(props, tiles.ALLOW_TREES["buildings"])
        self.assertEqual(render, {"fabric": {"family": "a"}, "finish": {}, "height_m": 3})
        self.assertEqual(rest, {"fabric": {"context": "b"}, "roof_plan": {"evidence": "x"}, "name": "n"})
        self.assertEqual(tiles.merge(render, rest), props)


class AtlasAdvertising(unittest.TestCase):
    def test_supplement_respects_detailed_terrain_and_full_width_clearance(self):
        bounds = [25.27, 54.68, 25.275, 54.685]
        def ad(fid, xy, **overrides):
            return feature(fid, {"type": "Point", "coordinates": xy}, kind="billboard",
                           **({"renderable": True, "mount": "freestanding", "width_m": 8, "rotation_deg": 0,
                               "lighting": "none"} | overrides))
        def layer(*features):
            return {"type": "FeatureCollection", "version": 1, "features": list(features)}
        local = ad("withheld", [25.271, 54.684], renderable=False, unresolved_reason="Local placement withheld")
        # The anchor does not touch the building, but the western end of its face does.
        conflict = ad("clip", [25.2741, 54.683])
        building = feature("east-wall", {"type": "Polygon", "coordinates": [[
            [25.27402, 54.68298], [25.27408, 54.68298], [25.27408, 54.68302],
            [25.27402, 54.68302], [25.27402, 54.68298],
        ]]})
        scene = {"bbox": bounds, "terrain": {"bbox": bounds, "rows": 2, "columns": 2, "elevations": [10] * 4},
                 "buildings": layer(building), "outdoor_advertising": layer(local)}
        atlas = {"outdoor_advertising": layer(
            ad("withheld", [25.271, 54.684]), conflict, ad("checked", [25.272, 54.683]),
            ad("outside", [25.272, 54.679]), ad("facade", [25.271, 54.681], mount="building"),
        )}
        tiles.supplement_atlas_advertising([tiles.Source(scene, 0)], atlas)
        self.assertEqual(scene["outdoor_advertising"]["features"], [local, atlas["outdoor_advertising"]["features"][2]])
        self.assertEqual(scene["metrics"]["outdoor_advertising"]["renderable"], 1)


class Synthetic(unittest.TestCase):
    def test_render_transfer_preserves_file_format_and_bytes(self):
        tile = {"column": 0, "row": 1, "buildings": []}
        data = tiles.render_file(tile)
        self.assertEqual(data, tiles.encode(tile))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            original = tiles.store(path, "tile-0-1", tile)
            self.assertEqual((path / original[0]).read_bytes(), data)
            if (ROOT / "harness/tile_binary.py").is_file():
                from harness import tile_binary, tile_files
                self.assertEqual(tiles.store_file(path, "tile-0-1", data), original)
                binary = tiles.render_file(tile, {"mesh_units_per_m": tile_binary.DEFAULT_MESH_UNITS})
                name, size, _, _ = tiles.store_file(path, "tile-0-1", binary)
                self.assertTrue(name.endswith(tile_binary.SUFFIX))
                self.assertEqual((path / name).read_bytes(), binary)
                self.assertEqual(len(binary), size)
                self.assertEqual(tile_files.load(path / name), tile)
                sparse = dict(tile, terrain={"rows": 2, "columns": 17, "absent": 32,
                                             "elevations": [None] * 16 + [4] + [None] * 16 + [5]})
                record = tiles.render_file(sparse)
                self.assertEqual(json.loads(record)["terrain"]["elevations"], [4, 5])
                self.assertEqual(tile_files.loads(record), sparse)

    def test_stored_tile_matches_its_encoded_bytes_on_all_platforms(self):
        with tempfile.TemporaryDirectory() as directory:
            tile = {"name": "Genių", "floors": 5}
            name, size, _, _ = tiles.store(Path(directory), "tile", tile)
            data = (Path(directory) / name).read_bytes()
            self.assertEqual(data, tiles.encode(tile))
            self.assertEqual(len(data), size)

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.scene = synthetic()
        cls.manifest = export(cls.scene, cls.temp.name)
        _, cls.loaded, cls.where, cls.context = by_feature(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_frame_axes(self):
        self.assertEqual(FRAME.cell(*at(10, 10)), (0, 0))
        self.assertEqual(FRAME.cell(*at(-10, 10)), (-1, 0))
        self.assertEqual(FRAME.cell(*at(10, 510)), (0, 1))  # z grows south
        lon, lat = at(10, 510)
        self.assertLess(lat, ORIGIN[1])

    def test_city_origin_is_bbox_centre(self):
        origin, size = tiles.city_frame("vilnius")
        config = json.loads((ROOT / "configs/vilnius.json").read_text())
        w, s, e, n = config["bbox"]
        self.assertAlmostEqual(origin[0], (w + e) / 2, places=12)
        self.assertAlmostEqual(origin[1], (s + n) / 2, places=12)
        self.assertEqual(size, 500)

    def test_assignment_rules(self):
        w = self.where
        self.assertEqual(w["b-centroid-1"], [(1, 0)])        # centroid x = 520, never clipped
        self.assertEqual(w["road-a"], [(0, 0)])              # first vertex
        self.assertEqual(w["road-b"], [(1, 0)])
        self.assertEqual(w["tree-1"], [(0, 0)])              # containing tile
        for fid in ("deck", "deck-way", "deck-stair", "deck-outline", "named-centerline"):
            self.assertEqual(w[fid], [(2, 1)], fid)          # whole bridge deck group in the deck tile
        self.assertEqual(w["far-namesake"], [(0, 1)])
        self.assertEqual(w["ramp"], [(2, 0)])                # with its target building
        self.assertEqual(w["spec:b-arch"], [(0, 1)])         # spec follows its target, not its origin
        self.assertEqual(w["spec:memorial"], [(1, 1)])
        self.assertEqual(sorted(w["lc-span"]), [(0, 0), (0, 1), (1, 0), (1, 1)])  # intersected tiles and raster halo
        self.assertIn((0, 0), w["lc-touch"])  # owner remains present alongside halo copies
        self.assertNotIn("tree-geo", w)                      # geography trees duplicate vegetation
        self.assertNotIn("regulated", w)

    def test_street_lighting(self):
        w = self.where
        self.assertEqual(w["lamp-rail"], [(2, 1)])     # bridgeOutline 77 -> deck outline tile, not its own (1, 1)
        self.assertEqual(w["lamp-in-deck"], [(1, 0)])  # inside the deck outline whose tile is (1, 0)
        self.assertEqual(w["lamp-edge"], [(2, 0)])
        lit = {(e["column"], e["row"]): {f["id"] for f in r["street_lighting_context"]} for e, r, _ in self.loaded}
        self.assertIn("lamp-edge", lit[(1, 0)])        # 10 m from the tile, its footprint reaches across
        self.assertNotIn("lamp-far", lit[(1, 0)])
        self.assertNotIn("lamp-edge", lit[(2, 0)])     # own lamps are never context
        for e, render, props in self.loaded:
            for lamp in render["street_lighting"]:
                self.assertFalse({"positionEvidence", "constructionId", "heightEvidence", "buildingConflict",
                                  "designation"} & set(lamp["properties"]))
            for lamp in render["street_lighting_context"]:
                self.assertIs(lamp["context"], True)
                self.assertIsInstance(lamp["order"], int)
        rail = next(p for e, r, p in self.loaded if (e["column"], e["row"]) == (2, 1))
        self.assertEqual(rail["street_lighting"]["lamp-rail"]["properties"]["designation"], "INDIVTILT")

    def test_layer_index(self):
        layers = self.manifest["layers"]
        self.assertIn("street_lighting", layers["tiled"])
        self.assertEqual(layers["global"]["monument_views"]["reason"], "camera preset")
        self.assertNotIn("tiles", layers["global"])

    def test_every_square_of_the_scene_has_a_tile(self):
        cells = {(t["column"], t["row"]) for t in self.manifest["tiles"]}
        self.assertEqual(cells, {(c, r) for c in (-1, 0, 1, 2) for r in (-1, 0, 1)})

    def test_render_and_props_split(self):
        for entry, render, props in self.loaded:
            for f in render["geography"]:
                self.assertFalse({"sourceUrl", "attribution", "sourceTimestamp"} & set(f["properties"]))
                if f["id"] == "memorial":
                    self.assertNotIn("name", f["properties"])
                if f["id"] == "road-a":
                    self.assertEqual((f["properties"]["name"], f["properties"]["osmId"]), ("A street", 11))
                if f["id"] == "path-far":
                    self.assertFalse({"name", "osmId"} & set(f["properties"]))
                if f["id"] in {"deck", "deck-outline"}:
                    self.assertEqual(f["properties"]["name"], "Deck bridge")
            if entry["column"] == 0 and entry["row"] == 0:
                self.assertEqual(props["geography"]["road-a"]["properties"]["sourceUrl"], "https://example.org/a")
                self.assertEqual(props["vegetation"]["tree-1"]["properties"]["leafType"], "broadleaved")
                self.assertIn("tree-geo", props["unrendered"]["geography"])
        self.assertEqual(self.manifest["monument_views"], [{"id": "mv", "monument_deck": "deck-outline"}])
        self.assertEqual(self.manifest["requires_tiles"], {"mv": [[2, 1]]})
        self.assertEqual(self.manifest["metrics"], {"m": 1})

    def test_context(self):
        near = self.context[(0, 0)]
        self.assertIn("road-b", near)       # shares the vertex (900, 100) with road-a, any distance
        self.assertIn("road-near", near)    # 20 m from road-a
        self.assertIn("path-near", near)    # 5 m from tree-1
        self.assertNotIn("path-far", near)  # 200 m away
        self.assertNotIn("road-a", near)    # own features are not context
        self.assertIn("road-a", self.context[(1, 0)])
        # A sculpture on a bridge deck in another tile gets the deck outline and its named centerline.
        self.assertTrue({"deck-outline", "deck", "named-centerline"} <= self.context[(1, 1)])
        for _, render, _ in self.loaded:
            for f in render["context"]:
                self.assertIs(f["context"], True)

    def test_round_trip(self):
        assert_round_trip(self, self.scene, self.temp.name)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as other:
            second = export(synthetic(), other)
            self.assertEqual(second, self.manifest)
            for entry in second["tiles"]:
                for key in ("file", "props"):
                    self.assertEqual((Path(other) / entry[key]).read_bytes(),
                                     (Path(self.temp.name) / entry[key]).read_bytes())

    def test_terrain(self):
        assert_terrain(self, self.scene, self.temp.name)

    def test_order_is_scene_index(self):
        index = {section: {f["id"]: i for i, f in enumerate(self.scene[section]["features"])}
                 for section in ("buildings", "geography", "vegetation", "land_cover")}
        seen = 0
        for _, render, _ in self.loaded:
            for section, ids in index.items():
                for f in render[section]:
                    self.assertEqual(f["order"], ids[f["id"]])
                    seen += 1
            for f in render["context"]:
                self.assertEqual(f["order"], index["geography"][f["id"]])
        self.assertGreater(seen, 0)


def second_district():
    west, north = at(1300, -50)
    east, south = at(2600, 700)
    rows, columns = 13, 17
    terrain = dict(bbox=[west, south, east, north], rows=rows, columns=columns, datum="test", source="synthetic",
                   elevations=[140 - 0.9 * c + 0.4 * r + (c * r % 5) * 0.2 for r in range(rows) for c in range(columns)])
    building = feature("d2-house", square(1800, 200, 1820, 220), height_m=6, height_status="Estimated", height_method="m")
    empty = {"type": "FeatureCollection", "features": []}
    return dict(version=1, title="Second", bbox=[west, south, east, north], terrain=terrain,
                buildings={"type": "FeatureCollection", "features": [building]}, geography=empty,
                vegetation=empty, land_cover=empty, sources=[{"url": "https://example.org/2"}])


class Origin(unittest.TestCase):
    def test_duplicate_cover_fragments_are_unioned_across_districts(self):
        first, second = synthetic(), second_district()
        first['land_cover']['features'].append(feature('shared-cover', square(1200, 100, 1450, 200), cover='meadow'))
        second['land_cover']['features'].append(feature('shared-cover', square(1400, 100, 1700, 200), cover='meadow'))
        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, loaded = tiles.load_bundle(directory)
            fragments = [f for _, render, _ in loaded for f in render['land_cover'] if f['id'] == 'shared-cover']
            self.assertTrue(fragments)
            merged = shape(fragments[0]['geometry'])
            self.assertTrue(merged.covers(Point(*at(1250, 150))))
            self.assertTrue(merged.covers(Point(*at(1650, 150))))
            self.assertAlmostEqual(merged.area, shape(square(1200, 100, 1700, 200)).area)

    def test_single_scene_uses_its_bbox_centre_and_city_on_request(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scene.json"
            scene = synthetic()
            path.write_text(json.dumps(scene))
            manifest = tiles.export_path(path, Path(directory) / "scene-origin")
            w, s, e, n = scene["bbox"]
            self.assertEqual(manifest["origin"], [(w + e) / 2, (s + n) / 2])  # geometryFor's originLon/Lat
            self.assertEqual(manifest["origin_kind"], "scene")
            city = tiles.export_path(path, Path(directory) / "city-origin", origin_kind="city")
            self.assertEqual((city["origin"], city["origin_kind"]), (tiles.city_frame("vilnius")[0], "city"))


class BakeOptIn(unittest.TestCase):
    def test_export_without_bake_drops_hlod_and_stale_baked_files(self):
        import argparse
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scene.json"
            path.write_text(json.dumps(synthetic()))
            out = Path(directory) / "tiles"
            tiles.export_path(path, out)
            stale = out / "hlod-l3-0-0-0123456789abcdef.bin"
            stale.write_bytes(b"old bake")
            other = out / "hlod-notes.txt"
            other.write_text("not a baked parent")
            manifest = json.loads((out / "scene.json").read_text())
            manifest["hlod"] = {"parents": {"L3:0,0": {"file": stale.name}}}
            (out / "scene.json").write_text(json.dumps(manifest))
            args = argparse.Namespace(scene=str(path), out=str(out), builds=Path(directory), city="vilnius")
            result = tiles.export_command(args)  # no `bake` attribute: the default is off
            self.assertNotIn("hlod", result)
            self.assertNotIn("hlod", json.loads((out / "scene.json").read_text()))
            self.assertFalse(stale.exists())
            self.assertTrue(other.exists())

    def test_cli_bake_is_opt_in_and_no_bake_is_accepted(self):
        from unittest import mock
        from harness import cli
        for argv, bake in ((["export-tiles", "x", "--out", "y"], False), (["export-tiles", "x", "--out", "y", "--bake"], True),
                           (["export-tiles", "x", "--out", "y", "--no-bake"], False)):
            with mock.patch("sys.argv", ["city", *argv]), mock.patch("harness.scene_tiles.export_command") as command:
                cli.main()
            args = command.call_args.args[0]
            self.assertEqual((args.bake, args.bake_min_level), (bake, 3), argv)


class AtlasRoadContinuations(unittest.TestCase):
    def test_rail_with_repeated_id_continues_across_the_cut(self):
        first, second = synthetic(), second_district()
        rail = dict(kind="rail", osmType="way", osmId=93, gauge_mm=1520)
        first["geography"]["features"] = [feature("rail", line((1100, 100), (1450, 100)), **rail)]
        second["geography"]["features"] = [feature("rail", line((1300, 100), (1700, 100)), **rail)]
        second["atlas_join"] = {"continue_streets": True}
        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, features, _ = tiles.reassemble(directory)
            tracks = features["geography"]
            continued = tracks["rail-continuation-1-0"]
            self.assertEqual(continued["properties"]["gauge_mm"], 1520)
            self.assertEqual(continued["geometry"]["coordinates"],
                             [tracks["rail"]["geometry"]["coordinates"][-1], list(at(1700, 100))])

    def test_footbridge_with_repeated_id_continues_across_the_cut(self):
        first, second = synthetic(), second_district()
        footbridge = dict(kind="bridge", highway="footway", osmType="way", osmId=93, width_m=3)
        first["geography"]["features"] = [feature("footbridge", line((1100, 100), (1450, 100)), **footbridge)]
        second["geography"]["features"] = [feature("footbridge", line((1300, 100), (1700, 100)), **footbridge)]
        second["atlas_join"] = {"continue_streets": True}
        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, features, _ = tiles.reassemble(directory)
            tracks = features["geography"]
            continued = tracks["footbridge-continuation-1-0"]
            self.assertEqual(continued["properties"]["width_m"], 3)
            self.assertEqual(continued["geometry"]["coordinates"],
                             [tracks["footbridge"]["geometry"]["coordinates"][-1], list(at(1700, 100))])

    def test_scoped_join_keeps_existing_shell_and_both_street_fragments(self):
        first, second = synthetic(), second_district()
        road = dict(kind="road", width=8, osmId=11, osmType="way")
        first["geography"]["features"] = [feature("road-seam", line((1100, 100), (1450, 100)), **road)]
        second["geography"]["features"] = [
            feature("road-seam", line((2000, 100), (1300, 100)), **road,
                    start_deck_join={"target": "other-deck"}, end_deck_join={"target": "covered-deck"},
                    plazaPavingSpans=[[0, 1]])]
        second["buildings"]["features"] += [
            feature("seam-shell", square(1430, 100, 1470, 140), height_m=10)]
        second["atlas_join"] = {"continue_streets": True, "existing_building_shells": {"seam-shell": ["b-roof"]}}

        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, features, _ = tiles.reassemble(directory)
            self.assertIn("b-roof", features["buildings"])
            self.assertNotIn("seam-shell", features["buildings"])
            streets = features["geography"]
            original = streets["road-seam"]
            continuation = streets["road-seam-continuation-1-0"]
            self.assertEqual(original["geometry"]["coordinates"][-1], continuation["geometry"]["coordinates"][-1])
            self.assertEqual(continuation["geometry"]["coordinates"][0], list(at(2000, 100)))
            self.assertIn("start_deck_join", continuation["properties"])
            self.assertNotIn("end_deck_join", continuation["properties"])
            self.assertEqual(continuation["properties"]["plazaPavingSpans"], [[0, 1]])


    def test_scoped_way_fills_unmapped_gap_inside_previous_bounds(self):
        from shapely import union_all
        from shapely.geometry import shape

        first, second = synthetic(), second_district()
        road = dict(kind="road", width=8, osmId=11, osmType="way")
        earlier = feature("road-seam", line((1100, 100), (1300, 100)), **road)
        later = feature("road-seam", line((1100, 100), (1600, 100)), **road)
        first["geography"]["features"] = [earlier]
        loop = feature("road-loop", line((1100, 100), (1050, 75), (1050, 125), (1100, 100)), **road)
        second["geography"]["features"] = [later, loop]
        second["atlas_join"] = {"continue_streets": True, "continue_street_gaps": [11]}

        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, features, _ = tiles.reassemble(directory)
            streets = features["geography"]
            self.assertEqual(streets["road-seam"], earlier)
            continued = shape(streets["road-seam-continuation-1-0"]["geometry"])
            old_shape = shape(earlier["geometry"])
            self.assertAlmostEqual(continued.intersection(old_shape).length, 0)
            expected = shape(later["geometry"])
            self.assertAlmostEqual(expected.difference(union_all([old_shape, continued])).length, 0)
            self.assertTrue(shape(streets["road-loop-continuation-1-0"]["geometry"]).equals(shape(loop["geometry"])))


class AtlasLandCoverContinuations(unittest.TestCase):
    def test_scoped_join_retains_existing_cover_and_holes_across_scene_boundary(self):
        from shapely.geometry import Point, shape

        first, second = synthetic(), second_district()
        forest = square(1350, 100, 1600, 400)
        forest["coordinates"].append(square(1500, 240, 1560, 310)["coordinates"][0])
        earlier = feature("mapped-wood", square(1350, 100, 1450, 400), cover="woodland")
        first["land_cover"] = {"features": [
            earlier, feature("existing-paving", square(1400, 420, 1440, 480), cover="paving"),
        ]}
        second["land_cover"] = {"features": [
            feature("mapped-wood", forest, cover="woodland"),
            feature("new-lawn", {"type": "GeometryCollection", "geometries": [
                square(1400, 420, 1600, 480), line((1520, 483), (1580, 483)),
            ]}, cover="lawn"),
        ]}
        second["atlas_join"] = {"continue_land_cover": True}
        with tempfile.TemporaryDirectory() as directory:
            tiles.export([tiles.Source(first, 0), tiles.Source(second, 1)], directory, ORIGIN)
            _, features, _ = tiles.reassemble(directory)
            cover = features["land_cover"]
            self.assertEqual(cover["mapped-wood"], earlier)
            continued = shape(cover["mapped-wood-continuation-1"]["geometry"])
            self.assertFalse(continued.covers(Point(at(1400, 150))))
            self.assertTrue(continued.covers(Point(at(1570, 150))))
            self.assertFalse(continued.covers(Point(at(1530, 270))))
            lawn = shape(cover["new-lawn"]["geometry"])
            self.assertEqual(lawn.geom_type, "Polygon")
            self.assertFalse(lawn.covers(Point(at(1430, 450))))
            self.assertTrue(lawn.covers(Point(at(1445, 450))))


class CityLattice(unittest.TestCase):
    def test_single_scene_export_does_not_run_merged_weld_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(tiles, 'check_terrain_weld', side_effect=AssertionError('unexpected weld gate')):
                result = tiles.export([tiles.Source(synthetic(), 0, 'single')], directory, ORIGIN)
        self.assertGreater(len(result['tiles']), 1)

    def test_height_patch_is_tiled_without_manifest_copy(self):
        scene = synthetic()
        left, top = at(100, 100)
        right, bottom = at(200, 200)
        detail = dict(bbox=[left, bottom, right, top], width=2, height=2,
                      origin_m=100, fade_m=10, heights_i16le="AAAAAAAAAAA=")
        scene["terrain_detail_height"] = detail
        with tempfile.TemporaryDirectory() as directory:
            manifest = tiles.export([tiles.Source(scene, 0, "single")], directory, ORIGIN)
            self.assertNotIn("terrain_detail_height", manifest)
            rendered = [json.loads((Path(directory) / entry["file"]).read_text()) for entry in manifest["tiles"]]
            matches = [tile for tile in rendered if tile.get("terrain_detail_height")]
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]["terrain_detail_height"], detail)
            assert_round_trip(self, scene, directory)

    def test_weld_gate_rejects_mismatch_and_accepts_equal_edges(self):
        previous = {(0, 0): lambda lon, lat: 100.0}
        tiles.check_terrain_weld(FRAME, 500, (1, 0), lambda lon, lat: 100.005, previous)
        with self.assertRaisesRegex(ValueError, 'Terrain weld exceeds'):
            tiles.check_terrain_weld(FRAME, 500, (1, 0), lambda lon, lat: 100.02, previous)

    def test_priority_prefers_lidar_and_preserves_a_shared_steep_slope(self):
        def grid(west, east, source, index, offset=0):
            left, bottom = FRAME.unproject(west, 100)
            right, top = FRAME.unproject(east, 0)
            heights = [offset + west + (east-west)*c/20 for _ in range(11) for c in range(21)]
            return tiles.Lattice(dict(bbox=[left, bottom, right, top], rows=11, columns=21,
                                      elevations=heights, source=source), index=index)
        coarse = grid(-200, 200, 'coarse', 0, offset=20)
        measured = grid(0, 200, 'measured', 1)
        lattice = tiles.CityLattice(FRAME, [coarse, measured], step_m=10,
                                    source_priority={'measured': 0, 'coarse': 1})
        self.assertAlmostEqual(lattice.value(5, 5), 50, delta=.01)
        same = tiles.CityLattice(FRAME, [grid(-200, 0, 'a', 0), grid(0, 200, 'b', 1)], step_m=10)
        for i in (-2, -1, 0, 1, 2, 6, 12):
            self.assertAlmostEqual(same.value(i, 5), i * 10, delta=.01)

    def test_equal_resolution_scenes_blend_at_priority_boundary(self):
        def grid(west, east, value, index):
            left, bottom = FRAME.unproject(west, 200)
            right, top = FRAME.unproject(east, 0)
            return tiles.Lattice(dict(bbox=[left, bottom, right, top], rows=21, columns=21,
                                      elevations=[value] * 441), index=index)
        first = grid(-200, 0, 100, 0)
        second = grid(0, 200, 120, 1)
        merged = tiles.CityLattice(FRAME, [first, second], step_m=10)
        self.assertEqual(merged.value(-1, 10), 100)
        self.assertLess(merged.value(1, 10), 101)
        self.assertAlmostEqual(merged.value(6, 10), 110, delta=.01)
        self.assertEqual(merged.value(12, 10), 120)

    def test_outside_coverage_transitions_to_fallback(self):
        left, bottom = FRAME.unproject(-100, 100)
        right, top = FRAME.unproject(0, 0)
        fine = tiles.Lattice(dict(bbox=[left, bottom, right, top], rows=2, columns=2,
                                  elevations=[120] * 4), index=0)
        calls = []
        def fallback(lon, lat):
            calls.append((lon, lat))
            x, _ = FRAME.project(lon, lat)
            return 100 + x / 10
        lattice = tiles.CityLattice(FRAME, [fine], step_m=10, fallback=fallback, fallback_blend_m=100)
        self.assertEqual(lattice.value(-1, 5), 120)
        self.assertEqual(lattice.value(5, 5), 115)
        self.assertEqual(lattice.value(10, 5), 110)
        self.assertEqual(lattice.value(20, 5), 120)
        self.assertTrue(calls)

    def test_coarse_infill_meets_existing_terrain_without_changing_it(self):
        def grid(west, east, spacing, height, **metadata):
            columns = (east - west) // spacing + 1
            rows = 100 // spacing + 1
            left, bottom = FRAME.unproject(west, 100)
            right, top = FRAME.unproject(east, 0)
            return tiles.Lattice(dict(
                bbox=[left, bottom, right, top], rows=rows, columns=columns,
                elevations=[height] * (columns * rows), **metadata,
            ), index=0 if west < 0 else 1)

        fine = grid(-100, 0, 10, 112)
        coarse = grid(0, 150, 25, 100, seamBlendM=80)
        lattice = tiles.CityLattice(FRAME, [fine, coarse], step_m=10)

        self.assertEqual(lattice.value(-1, 5), 112)
        self.assertEqual(lattice.value(0, 5), 112)
        self.assertGreater(lattice.value(1, 5), 111)
        self.assertEqual(lattice.value(4, 5), 106)
        self.assertEqual(lattice.value(8, 5), 100)
        self.assertEqual(lattice.value(9, 5), 100)

        bounded = tiles.Lattice(coarse.terrain, index=1, edge_margin=40)
        lattice = tiles.CityLattice(FRAME, [fine, bounded], step_m=10)
        self.assertEqual(lattice.value(-1, 5), 112)
        self.assertEqual(lattice.value(15, 5), 100)
        self.assertEqual(lattice.value(17, 5), 106)
        self.assertEqual(lattice.value(19, 5), 112)
        self.assertEqual(lattice.value(25, 5), 112)

    def test_merged_bundle_has_no_terrain_seams(self):
        first, second = synthetic(), second_district()
        sources = [tiles.Source(first, 0, "first"), tiles.Source(second, 1, "second")]
        with tempfile.TemporaryDirectory() as directory:
            manifest = tiles.export(sources, directory, ORIGIN)
            _, loaded = tiles.load_bundle(directory)
            lattice = manifest["terrain"]["city_lattice"]
            # finest district spacing (first: 1500 m / 30 columns = 50 m), floored to 0.1 m
            self.assertAlmostEqual(lattice["step_m"], 50.0, delta=0.1)
            step, datum = lattice["step_m"], manifest["terrain"]["datum_m"]
            nodes, grids = {}, {}
            for entry, render, _ in loaded:
                grid = render["terrain"]
                self.assertEqual(grid["lattice"]["kind"], "city")
                grids[(entry["column"], entry["row"])] = grid
                i0, j0 = grid["lattice"]["column"], grid["lattice"]["row"]
                for r in range(grid["rows"]):
                    for c in range(grid["columns"]):
                        value = grid["elevations"][r * grid["columns"] + c]
                        self.assertEqual(nodes.setdefault((i0 + c, j0 + r), value), value)  # shared nodes identical
            # node values are the first containing district grid, interpolated like geometry.js
            lon, lat = FRAME.unproject(10 * step, 4 * step)
            self.assertEqual(nodes[(10, 4)], round(tiles.elevation(first["terrain"], 0, lon, lat), 3))
            lon, lat = FRAME.unproject(40 * step, 4 * step)
            self.assertEqual(nodes[(40, 4)], round(tiles.elevation(second["terrain"], 0, lon, lat), 3))
            worst = 0
            for (column, row), grid in grids.items():
                for neighbour in ((column + 1, row), (column, row + 1)):
                    other = grids.get(neighbour)
                    overlap = other and tiles.intersect(grid["bbox"], other["bbox"])
                    if not overlap:
                        continue
                    for i in range(9):
                        for j in range(9):
                            lon = overlap[0] + (overlap[2] - overlap[0]) * i / 8
                            lat = overlap[1] + (overlap[3] - overlap[1]) * j / 8
                            worst = max(worst, abs(tiles.elevation(grid, datum, lon, lat)
                                                   - tiles.elevation(other, datum, lon, lat)))
            self.assertLess(worst, 1e-6)


def assert_round_trip(case, scene, directory):
    manifest, features, architecture = tiles.reassemble(directory)
    for section in tiles.FEATURE_SECTIONS:
        original = {f["id"]: f for f in (scene.get(section) or {}).get("features", [])}
        case.assertEqual(set(features[section]), set(original), section)
        for fid, f in original.items():
            case.assertEqual(features[section][fid], f, f"{section} {fid}")
    case.assertEqual(architecture, {spec["target"]: spec for spec in scene.get("architecture", [])})
    for key, value in scene.items():
        if key in {"terrain_detail_height", "terrain_detail_normal"}:
            # Fine terrain belongs only to the render leaves intersecting the patch.
            case.assertNotIn(key, manifest)
            frame = tiles.Frame(manifest["origin"], manifest["tile_size_m"])
            bounds = frame.metric(value["bbox"])
            _, loaded = tiles.load_bundle(directory)
            for entry, render, _ in loaded:
                cell = frame.square(entry["column"], entry["row"])
                if tiles.overlaps(cell, bounds):
                    case.assertEqual(render[key], value, key)
                else:
                    case.assertNotIn(key, render)
        elif key not in {*tiles.FEATURE_SECTIONS, "architecture", "terrain", "version"}:
            case.assertEqual(manifest[key], value, key)
    case.assertEqual((manifest["version"], manifest["kind"]), (3, "city-tiles"))
    for section in tiles.FEATURE_SECTIONS:
        if isinstance(scene.get(section), dict):
            case.assertEqual(manifest["collections"][section],
                             {k: v for k, v in scene[section].items() if k != "features"}, section)


def assert_terrain(case, scene, directory):
    manifest, loaded = tiles.load_bundle(directory)
    lattice = tiles.Lattice(scene["terrain"])
    datum = manifest["terrain"]["datum_m"]
    case.assertEqual(datum, lattice.datum_m)
    grids = {(e["column"], e["row"]): (e, r["terrain"]) for e, r, _ in loaded}
    covered = set()
    for (column, row), (entry, grid) in grids.items():
        offset = grid["lattice"]
        case.assertEqual(grid["datum_m"], datum)
        for r in range(grid["rows"]):
            for c in range(grid["columns"]):
                index = (offset["row"] + r) * lattice.columns + offset["column"] + c
                case.assertEqual(grid["elevations"][r * grid["columns"] + c], lattice.elevations[index])
                covered.add(index)
        extent = tiles.union(entry["bbox"], entry["content_bounds"])
        g = grid["bbox"]
        case.assertTrue(g[0] <= max(extent[0], lattice.bbox[0]) + 1e-12 and g[2] >= min(extent[2], lattice.bbox[2]) - 1e-12)
        case.assertTrue(g[1] <= max(extent[1], lattice.bbox[1]) + 1e-12 and g[3] >= min(extent[3], lattice.bbox[3]) - 1e-12)
        # Neighbours agree wherever their grids overlap, and agree with the version 1 grid.
        for neighbour in ((column + 1, row), (column, row + 1)):
            if neighbour not in grids:
                continue
            other = grids[neighbour][1]
            overlap = tiles.intersect(g, other["bbox"])
            if not overlap:
                continue
            for i in range(7):
                for j in range(7):
                    lon = overlap[0] + (overlap[2] - overlap[0]) * i / 6
                    lat = overlap[1] + (overlap[3] - overlap[1]) * j / 6
                    a = tiles.elevation(grid, datum, lon, lat)
                    b = tiles.elevation(other, datum, lon, lat)
                    v1 = tiles.elevation(scene["terrain"], datum, lon, lat)
                    case.assertAlmostEqual(a, b, delta=1e-6)
                    case.assertAlmostEqual(a, v1, delta=1e-6)
    case.assertEqual(len(covered), len(lattice.elevations))  # the whole version 1 grid survives


@unittest.skipUnless(FROZEN_PILOT.is_file() and WEST.is_file(), "built pilot and west scenes required")
class RealScenes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        origin, _ = tiles.city_frame("vilnius")
        cls.cases = []
        live = [("west-live", LIVE_WEST)] if LIVE_WEST.is_file() else []  # has street_lighting, hydrography
        for name, path in (("pilot", FROZEN_PILOT), ("west", WEST), *live):
            scene = json.loads(path.read_text())
            directory = Path(cls.temp.name) / name
            cls.cases.append((name, scene, directory, export(scene, directory, origin)))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_round_trip(self):
        for name, scene, directory, _ in self.cases:
            with self.subTest(name):
                assert_round_trip(self, scene, directory)

    def test_terrain(self):
        for name, scene, directory, _ in self.cases:
            with self.subTest(name):
                assert_terrain(self, scene, directory)

    def test_budget_and_provenance(self):
        for name, scene, directory, manifest in self.cases:
            with self.subTest(name):
                for entry in manifest["tiles"]:
                    self.assertLess(entry["gzip_bytes"], tiles.COMPRESSED_BUDGET)
                    text = (directory / entry["file"]).read_text()
                    for key in ('"sourceUrl"', '"attribution"', '"sourceTimestamp"'):
                        self.assertNotIn(key, text)
                    render = json.loads(text)
                    for section in tiles.FEATURE_SECTIONS:
                        for f in render.get(section, []) + (render["context"] if section == "geography" else []):
                            if "osmId" in f["properties"]:  # only roads keep it (road-flow.js junction key)
                                self.assertEqual((section, f["properties"]["kind"]), ("geography", "road"))

    def test_deterministic(self):
        name, scene, directory, manifest = self.cases[1]
        with tempfile.TemporaryDirectory() as other:
            origin, _ = tiles.city_frame("vilnius")
            self.assertEqual(export(json.loads(WEST.read_text()), other, origin), manifest)


if __name__ == "__main__":
    unittest.main()


class TileBudget(unittest.TestCase):
    """The leaf geometry budget (docs/BUILDING-FABRIC.md): the report goes into metrics.tile_geometry, and
    --strict-tile-budget fails a build with a leaf over budget."""

    def run_check(self, over, strict):
        report = {"budget": {"vertices": 600000, "mb": 30}, "generator": "x", "seconds": 0.1, "over": over,
                  "leaves": {"4,3": {"vertices": 700000 if over else 500000, "mb": 26.0, "ms": 200}}}
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "scene.json").write_text(json.dumps({"version": 3, "tiles": []}))
            done = type("Done", (), {"returncode": 0, "stdout": json.dumps(report), "stderr": ""})()
            with patch.object(tiles.subprocess, "run", return_value=done), patch.object(tiles.shutil, "which", return_value="node"):
                result = tiles.tile_budget(directory, strict=strict)
            return result, json.loads(Path(directory, "scene.json").read_text())

    def test_report_is_recorded(self):
        result, manifest = self.run_check([], strict=True)
        self.assertEqual(manifest["metrics"]["tile_geometry"]["leaves"]["4,3"]["vertices"], 500000)
        self.assertEqual(result["over"], [])

    def test_strict_fails_a_leaf_over_budget(self):
        with self.assertRaises(ValueError):
            self.run_check(["4,3"], strict=True)
        result, manifest = self.run_check(["4,3"], strict=False)
        self.assertEqual(manifest["metrics"]["tile_geometry"]["over"], ["4,3"])
