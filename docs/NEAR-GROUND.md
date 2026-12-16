# Near ground

At gameplay distance the ground between streets and buildings used to be the orthophoto, magnified: about 1.8 m per
photo pixel, painted at 72 % over the land-use colours into the base map's local window. The near-ground stage gives
every 2 m of a detailed tile a surface class, and the game draws each class near the camera with a small shared detail
texture, tinted by the photo's low-frequency colour. It is on by default since 2026-12-12; `?ground=1` draws the previous ground for comparison.
Evidence and numbers: docs/evidence/near-ground/REPORT.md.

## Build

The stage runs on a tiled bundle after `./city export-tiles` and `./city base` (it needs the base layer's
orthophoto tiles). It is offline and reads only the bundle.

```sh
./city near-ground vilnius --area naujamiestis-blocks      # leaves inside an area configuration's bbox
./city near-ground vilnius --area west                     # a second configured area
./city near-ground vilnius --tiles '0,5;0,6'               # named leaves
./city near-ground vilnius                                 # every leaf of generated/vilnius-tiles
./city near-ground vilnius --bundle <dir> --area old-town  # another bundle directory
```

`./city build <area> --tiles` runs the stage itself after the export (and, for the city, after the base layer).
A district bundle has no orthophoto of its own: it takes the photo and the land use from the city's tiled bundle
beside it (`<output>/vilnius-tiles`, or `--imagery <dir>` on the command), offset into the district's frame; without
either the build prints `near-ground skipped: …` and goes on.

It writes `<bundle>/near-ground/ng-<column>_<row>-<hash>.bin` per leaf and `<bundle>/near-ground/index.json`
(format, classes, sources, method, per-tile bytes, SHA-256, class and evidence shares). Runs add to the index; a
rebuilt tile replaces its old file. The scene manifest and the tiles are not changed. A rebuild from the same bundle
is byte-identical (`tests/test_near_ground.py` checks it; the report records it on the real bundle).

Review a tile's map beside the photo:
`.venv/bin/python scripts/near-ground-review.py <bundle> <out-dir> 0,5`.

## Classes

`configs/near-ground.json` holds the classes, their reference colours (the atlas layer means, artistic estimates of
dry summer daylight), roughness and the mapping from land-cover parcels. The classes are lawn, meadow, worn grass and
bare soil, sand, gravel, asphalt yard, concrete, paving, forest floor, garden, railway ballast, water edge, setts,
rubber and artificial turf (mapped only), plus `reserved`.

Each cell carries an evidence status:

| Status | Where | Source |
|---|---|---|
| observed | a mapped land-cover parcel names the surface | OSM `surface`/`landcover`, Vilnius municipal mowing parcels |
| derived | the orthophoto colour and the land use decide; rail ballast beds and water edges | ORT10LT 2024–2026 (bundle WebPs), base land use |
| estimated | parcels from land-use rules (OSM meadow, parking, hardstanding); shadow, canopy and unresolved cells filled from the nearest class | rules in `harness/near_ground.py` |
| reserved | under buildings, carriageways, paths, platforms, plazas and water, or outside the tile's content | the tile's own geometry draws there |

Order:

1. **Shadows of the photograph.** Building footprints at their height and tree crowns (discs at the tree's height) of
   the tile and its eight neighbours give an occluder height grid. The photo's sun is estimated per tile: the azimuth
   (90–270°, 15° steps) and elevation (40, 50, 60°) whose predicted cast shadow is darkest against the open ground
   around it (at the 37 review leaves: azimuth 105–135°, elevation 50–60°, contrast 0.15–0.20; a tile with too few
   occluders uses 165° / 50°, marked estimated). A cell is in shadow when it is in that cast shadow (one cell of
   margin), or dim (value under 0.42) in a longer zone 15° lower, or very dark or blue-cast.
2. **Photo classes.** In shadow nothing is decided except vegetation by chromaticity (green over 0.37 of r+g+b,
   estimated lawn or forest floor). Elsewhere: vegetation index above 0.035 or green chromaticity is grass (meadow
   when yellowish or in mapped grass or farm land, forest floor in mapped forest, estimated lawn under a dark canopy);
   grey under value 0.44 is asphalt, above 0.56 concrete, between them paving in commercial land use, but pale grey
   within 8 m of a footprint (a leaning roof or a lit wall in the photo) and very pale grey (0.72) outside commercial
   and industrial land use decide nothing; warm hues are sand, gravel or worn soil.
   Follow-up 3 refinements: a predicted shadow over a brightly lit pixel (value over 0.6) is not shadow; a bright
   pixel (value over 0.7) is vegetation only if green is more than 0.36 of its colour (pale stone has a positive
   excess green); pale grey decides nothing only within 8 m of a block of 20 m or more and 2 m of the rest; "cool
   grey" (blue strongest, saturation under 0.24: paving under the photo's blue grade) counts as grey; in a dense
   setting (building cover at least 0.3 within 60 m) pale grey and pale warm stone are paving.
3. Ballast beds and water edges; then mapped parcels, which are never moved afterwards (rubber and artificial turf
   keep classes of their own).
4. **Calm patches.** Derived and estimated patches under 40 m² (10 cells) dissolve, hard surfaces (asphalt,
   concrete, paving, setts) measured as one group, and each hard patch takes its most common member class (a yard is
   one surface, not a speckle); two 3 × 3 majority passes smooth the outlines. Derived hard surface must touch a road,
   path, building or mapped paving.
5. **Fill.** Enclosed courtyards first: ground fully surrounded by footprints (the tile's and its neighbours',
   judged 120 m around the tile, gaps up to 8 m closed, so a gate or a passage under a building does not open it).
   Inside a courtyard, shaded "vegetation" guesses are dropped and the shadow takes its class from the courtyard's own
   sunlit ground; a courtyard with no sunlit cell takes the prior of its setting from `shadow_priors` in
   `configs/near-ground.json` (dense block, building cover ≥ 0.3 within 60 m: paving; open estate: lawn). Other
   unresolved cells take the nearest resolved class. All filled cells are estimated; `index.json` records per tile
   the classes by source (mapped, derived_sunlit, estimated_photo, filled_under_shadow, filled_other, prior) for all
   ground and for courtyards, and each courtyard of 100 m² and more (centre, area, how it was filled). The reserved
   mask last (reserved cells keep the nearest ground class so that edges blend).

Garden has no source yet (no allotment polygons in the base).

A second grid, 8 m, stores the photo's linear colour divided by the class reference colour (log2, one byte per
channel), averaged over sunlit, shadow-free ground cells outside tree crowns. The game keeps its luminance and 55 % of
its hue, each channel within 15 % of the luminance and blue never above it, then holds each class's mean colour
(reference × tint) inside the class's `bounds` in `configs/near-ground.json`: sRGB value and saturation ranges. Lawn's
lowest value is production's lawn swatch, so lawn in sun never ends darker than production; forest floor's lowest is
production woodland. Only the mean is bounded: the texture's own detail rides on top unchanged.

## File format

`NGC1` header (20 bytes, little-endian): magic, version 1, cell metres, n, tint n, tint cell metres, reserved byte,
float32 x0 and z0 of the grid's north-west corner in the city frame (one cell of margin outside the tile). Then zlib:
n × n class bytes (class in bits 0–3, status in bits 6–7, rows north to south), then tint n × tint n × 3 bytes.
A 500 m leaf has n = 252 and tint n = 63.

## Game

By default (not with `?ground=1`) the game installs `game/src/near-ground.js` through `land-cover.js setNearGround`:

- One atlas for the city: a texture array, 16 albedo layers and 16 slope layers, generated in a worker
  (`near-ground-atlas-worker.js`) from seeded periodic noise. 256 px layers on `high`, 128 px on `low` and `minimal`.
- Per leaf: the class map is fetched when the tile's ground material is made, decoded in a worker
  (`near-ground-decode-worker.js`) to one RGBA texture (class byte, tint resampled to the cell) and bound as a uniform of the existing ground material. No extra draw call, one shared
  program for every tile ground. Tiles farther than 1.3 km from the camera release their texture (kept compressed in
  memory) and re-upload when the camera comes back.
- Per pixel: the class is read at four cells around a noise-warped position and blended (soft, irregular edges); each
  class is sampled at two scales and angles mixed by a 37 m noise; the result replaces the production colour with a
  weight that falls from 1 to 0 between 0.45 and 2.2 m per pixel and between 650 and 1250 m from the camera.
  Roughness comes from the class, the slope tilts the normal.
- Season, weather and night are not baked: the class map only says what the surface is. Night needs nothing of its
  own: the near ground is the same lit material as the rest of the tile ground (sun, sky, street-light irradiance).

### How a season would change a class without a rebuild

A season is run-time material state over the same class map. The provider's per-class uniforms (`nearRef`,
`nearBounds`, `nearRoughness`, shared by every tile ground) would be swapped for a season's set: autumn lowers lawn and
meadow saturation and moves their reference towards straw, forest floor towards leaf litter; a wet day lowers
roughness and value for asphalt, paving and soil; winter adds one more per-class number, a snow cover share (lawn,
meadow, forest floor and garden fully, worn soil and gravel mostly, asphalt yards partly, by slope and the photo's
tint), blended towards a snow layer of the atlas. Changing uniforms needs no new files and no shader recompile. Not
built.
- The Gediminas Hill tiles (measured relief and photo overlay) keep production: they already use two more texture
  units.

Review switches: `?groundDebug=1` paints every ground pixel by the layer that supplied it (counted by
`game/scripts/near-ground.mjs --debug`), `?nearDebug=1|2|3|6|7` shows the near colour unlit, the tint, the weight,
the slope and the class id (for colour masks, `docs/evidence/near-ground/colour_means.py`).

Capture: `node game/scripts/near-ground.mjs --url <preview> --out <dir> --tag g2 --query ground=2 [--debug] [--frames 60]`.
