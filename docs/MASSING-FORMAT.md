# Massing format (draft for the tile session, not frozen)

Status 2026-12-09: draft 2, with the tile session's answers to draft 1 folded in (binary kept; per-layer chunk
size; 28-byte object record with owner leaf, night and use; base as the minimum of G; G checksum in the index;
winding stated). Freezes when the tile session confirms. Design context: docs/TILE-PIPELINE.md sections 1 and 12.
Implementation: `harness/city_massing.py`, `harness/city_massing_encode.py`; `./city massing <city>` builds it,
`./city massing-dump <chunk.bin>` prints a chunk, `./city massing-preview <dir>` serves the harness preview.

## What it is

The M level of the view ladder (G ground, M massing, D detail): every building of the municipality as a
vertex-coloured mass with a proxy roof, a block aggregate for farther views, a landmark layer that persists under the
blocks, and canopy masses. No textures. All decisions (simplified outline, eave and ridge heights, roof form, roof
and wall colour, importance) are made by the harness; the runtime only builds walls from rings and draws the roof
triangles it is given. Buildings owned by a detailed scene carry that scene's height, roof class and colours, so a
building looks the same at M and D.

## Addressing

- Tiled manifest (`scene.json`, version 3) gains `massing: {version, file, sha256, bytes}` pointing to the index
  `massing-<16 hex>.json`.
- Index: `{version, kind: "city-massing", origin, leaf_size_m: 500, datum_m, ground, layers, chunks, totals,
  importance_threshold, use_classes, attributes}`. `layers.<name>.chunk_size_m` is per layer (2000 for every layer
  now; `m2` may move to 4000 without a format change). `ground` names the G base file and its SHA-256 the bases
  were sampled from: M is valid only against that G, and the registry reruns `massing` when that file changes
  (it is a recorded input of the stage).
  `chunks` is a list of `{key: "c,r", column, row, bbox: [x0, z0, x1, z1], m1, m2, landmarks, canopy, props}`, each
  layer entry `{file, sha256, bytes, gzip_bytes, objects, vertices, triangles, geometric_error_m}` or absent when
  the chunk has none. Chunk `c,r` covers x in [2000 c, 2000 (c+1)), z likewise, city metric frame (x east, z south,
  metres from `origin`, the same frame as the 500 m leaves; a chunk is exactly 4 x 4 leaves).
- Files: `massing-<layer>-<c>-<r>-<16 hex>.bin` (content-addressed like every generated file), props
  `massing-props-<c>-<r>-<16 hex>.json`.
- An object belongs to the chunk of its outline's representative point; it may extend past the chunk edge.

## Layers and geometric error

`geometric_error_m` is the error committed by drawing this layer instead of the next finer one (3D Tiles sense):

| Layer | Content | Error against | How the harness measures it |
|---|---|---|---|
| `m1` | every building: outline simplified (1.5 m), proxy roof | D (or the true building) | max over objects of the outline's Hausdorff distance plus the proxy roof deviation |
| `m2` | blocks: footprints merged per street cell, outline simplified (6 m), area-weighted height; landmarks left out | `m1` | max over blocks of outline Hausdorff distance and area-weighted RMS height deviation |
| `landmarks` | high-importance buildings, outline simplified (0.5 m), proxy roof | D | as `m1` |
| `canopy` | woods and merged tree crowns, outline simplified (4 m), canopy top | D trees | crown buffer plus simplification |

The runtime chooses per chunk the coarsest layer whose projected error is under the device profile's pixel target
(`error_m * pixelScale / distance`), and draws `landmarks` whenever it draws `m2` for that chunk. `m1` is complete
(it includes the landmarks), so `m1` alone is always correct.

## Binary layout (`.bin`, little-endian, every array 4-byte aligned)

```
header, 32 bytes
  0  char[4]  magic "VTMS"
  4  u16      format version (1)
  6  u8       layer: 1 m1, 2 m2, 3 landmarks, 4 canopy
  7  u8       reserved
  8  i32      chunk column      12 i32  chunk row
 16  u32      objects N         20 u32  vertices V
 24  u32      triangles T       28 u32  rings R
objects, N x 28 bytes
  0  u16 vertex count   2  u16 triangle count   4  u8 ring count   5  u8 roof class   6  u8 importance   7  u8 flags
  8  i16 base: minimum of G under the outline, decimetres above datum_m
 10  u8[3] roof sRGB   13  u8[3] wall sRGB   16  u16 eave, decimetres above base
 18  i16 owner leaf column   20  i16 owner leaf row   (-32768 both: not in a detailed scene)
 22  u8 night: lit-window share at 22:00, 0–255 (reserved, 0 until the night stage)
 23  u8 use class: 0 unknown, 1 residential, 2 office, 3 retail, 4 industrial, 5 civic, 6 other
 24  u8 canopy kind (canopy layer): 0 unknown, 1 deciduous, 2 coniferous, 3 mixed (OSM leaf_type on woods and
     trees; 0 for buildings and until the stage reads it)
 25  u8[3] reserved (0)
rings, R x u16       vertices in each ring, in object order (outer ring first, then holes)
vertices, V x 3 x i16
  x, z: decimetres from the chunk centre (±3276 m)    y: top above the object's base, decimetres
  each object's ring vertices come first, then interior roof points (ridge and hip points)
triangles, T x 3 x u16    roof (or canopy top) triangles, indices local to the object's vertices
```

- Walls: for each ring edge (i, i+1) one quad from `base - 0.5 m` up to `y_i` and `y_i+1`. Gable ends need no
  special case: ridge end points are inserted into the ring, so the wall top follows the roof. The base is the
  minimum of G under the outline, so the uphill side is buried by the wall foot and the downhill side never floats.
- Winding: outer rings counter-clockwise and holes clockwise in (x, z) as stored; roof triangles counter-clockwise
  seen from above. Rings have no repeated closing vertex.
- Owner leaf: a building of a detailed scene carries the 500 m leaf that owns it in the tiled export (the leaf of its
  centroid, the export's rule). The runtime hides that object exactly when that leaf, or a parent containing it, is
  drawn; objects without an owner leaf are never hidden by D. The seam check verifies one owner per building.
- Cross-fade: object ids in the props file are D's building ids (dither seed); height, roof class and colours are the
  same decisions as D.
- Importance: 0–255 is the score 0–1 times 255; the index's `importance_threshold` (153 now) is the landmark layer's
  cut on the same scale.
- Roof class: 0 flat, 1 gable, 2 hip, 3 shed, 4 pyramid, 5 dome, 6 mixed (block). `flags`: bit 0 height defaulted
  (Synthetic), bit 1 owned by a detailed scene, bit 2 landmark recipe, bit 3 also in `landmarks`.
- Seasons and weather are applied by the runtime's materials, never baked: colours are the neutral summer values,
  and the runtime recolours by roof class (snow) and canopy kind (bare broadleaf in winter).
- Colours are the authored sRGB values (D's palette rule, ported to the harness, multiplied by the mean tone of
  D's roof texture), so the runtime converts them like any `THREE.Color` hex.
- Props (`.json`): `{ids: [...], height_class: [...], sources: {...}}` in object order, for cards and picking,
  loaded on demand.

## Measured size (H2 build 2, 2026-12-09)

OpenStreetMap snapshot 2026-12-03 (newest object), municipality boundary, 109 detailed scenes of the 2026-12-06
atlas: 105 599 buildings (99 462 OSM outlines, 6 137 from detailed scenes), 141 chunks. Blocks merge buildings of
one street cell within 15 m; canopy 11 m woods and 10 m tree clusters with a 6 m sloped edge (her choice, option B).

| | Objects | Vertices | Gzip | Geometric error |
|---|---|---|---|---|
| Densest chunk (3,-5), `m1` | 3 197 | 20 884 | 120 KB | 1.5 m |
| Densest chunk (3,-5), `m2` | 241 | 2 843 | 21 KB | 65 m |
| Median chunk (5,-3), `m1` | 543 | 3 452 | 21 KB | 1.5 m |
| City `m1` (134 files) | 105 633 | about 737 000 | 4.61 MB | 1.2–2.2 m |
| City `m2` (134 files) | 13 693 | 123 451 | 0.91 MB | 4–83 m, median 43 m |
| City `landmarks` | about 1 330 | about 22 000 | 0.17 MB | 1.2 m |
| City `canopy` | 12 377 | about 180 000 | 1.59 MB | 8 m |

`m2` error is the outline's Hausdorff distance to its buildings (courtyards and gaps inside a street cell filled)
or the height spread, whichever is larger. At a 16-pixel target on a 1000-pixel-high 45° view (pixelScale 1207),
`m1` must take over from `m2` at about 3.2 km for the median chunk and 6.3 km for the worst. Build: 171 s cold at
load 4–5 (OSM pass 108 s); stage cache about 125 MB.

## What grows with the city

The number of chunks (with the area built) and the index (about 150 bytes per chunk). A view loads only the chunks
in its radius; the bytes and vertices per chunk are bounded by the densest chunk above. No layer is city-wide in one
file.

## Alternatives offered

- **JSON arrays** (as the base layer) instead of the binary file: easier to inspect, about 2–3 times larger raw and
  1.5 times gzip, parsed rather than mapped. The harness can write both from the same stage.
- **Footprint plus parameters** (ring, eave, roof class, ridge axis) and the runtime builds the roof: about 40 % fewer
  bytes, but the roof rule would live in JavaScript again. Not recommended.

## Questions for the tile session

Answered by the tile session on draft 1: binary (with a harness dump tool); 2000 m for every layer with the chunk
size per layer in the index; i16 decimetres and u16 local indices (the runtime keeps Int16 positions and RGBA8
colour, normals from screen derivatives, merges or splits at 65k vertices); base per object as the minimum of G,
with the G checksum in the index. Open: none from the harness side.

## Optional distant lamps (v1)

The index may include `lamps: {version: 1, file, sha256, bytes, count}`. The file is
`massing-lamps-<16 hex>.bin`. It holds one marker per owning street-light record with a known positive
height and at least one head. Exclude context copies. Each record is four little-endian signed 16-bit integers,
in order X, Y, Z and owner. X and Z are decimetres from the owner leaf's northwest corner. Y is the height above
the base datum in decimetres, estimated from the base terrain plus mounting height. The last field is
`256 * column + row + 128` for signed 8-bit columns and rows. Ownership follows the detailed scene, including
deck groups. Locations are mapped, the appearance is synthetic and there is no deck-height correction at this
distance. A detailed owner suppresses its marker. This layer has no picking, supports or dynamic shadows.

The game can read older indexes. The normal city massing command includes lamps when given a matching
tile bundle. To regenerate only this layer for an unchanged city, run
`python -m harness.massing_lamps <city-tiles> <city-massing> <fresh-output>/city-massing` using the matching
staged directories. Replace the example names with the city's actual directory names. Verify the resulting
archive before updating a release lock. See the review.
