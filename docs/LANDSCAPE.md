# Ground cover and trees

Open the detailed city preview and choose **Gediminas Avenue** or **Neris embankment** under **Roads and paths**. In the west preview, choose **Lazdynai courtyard**. **Map layers** lets you toggle buildings and trees at the current camera. Select a tree to inspect its evidence. **Try without buildings or names** opens the recognition views.

## Construction

```sh
./city build pilot
./city build west
npm --prefix game run build
./city preview pilot
./city preview west --port 8766
./city build pilot --offline
./city build west --offline
./city street-coverage vilnius --offline
```

The version 1 scene adds two optional WGS84 GeoJSON collections, `land_cover` and `vegetation`. Each has a corresponding entry in `metrics`. Older bundles render with their existing ground material and mapped tree points. The compiled game reads the scene locally.

- The constructor resolves ground-level OSM ways and multipolygons. An explicit surface has priority. Specific parcels take precedence within a class of evidence. Buildings, water and street surfaces reserve their own space. The municipal adapter fills gaps using the city's paired mowing type and maintenance zone. These management records distinguish short grass from meadow. Park, garden and comparable green land-use boundaries fill otherwise unknown ground with an **estimated** meadow material; they do not prove that the entire area is grass. The game bakes the disjoint regions into a ground texture that follows the elevation grid, with metre-scale detail for walking views. [Municipal mowing map and legend](https://gis.vplanas.lt/arcgis/rest/services/Interaktyvus_zemelapis2/Miesto_tvarkymas_VMSA/MapServer/37) · [OSM source and terms](https://www.openstreetmap.org/copyright)

- The city base also reads OSM `landcover` and mapped area `surface` tags. It retains green parcels from 50 m² and surface parcels from 25 m². Its render order puts estimated parking and sports pitches below mapped green, then puts explicit area surfaces above green, with water and the road network on top. Larger polygons are drawn before smaller ones within an evidence level. Area totals are raw sums and can overlap; they are not an exclusive coverage budget. In detailed scenes, the tile material takes precedence over the base for mapped cover, while unclassified ground samples the backdrop where available.

To refresh only the detailed land-cover layers of a saved street-atlas snapshot, use `./city refresh-land-cover generated/vilnius`, then `./city export-tiles generated/vilnius --out generated/vilnius-tiles` and rebuild the base. The refresh is offline, checks the old scene and source hashes, retains snapshot parcel overlays and holes, writes content-addressed replacements, and atomically switches the atlas manifest after all details succeed. When a newly recognised OSM relation is incomplete in the original bounded extract, it may use the separately dated and receipted cached country PBF geometry; unavailable relations are reported. Identical cover retains the previous detail and receipt hashes. It does not update buildings, roads, vegetation or other scene layers.
- The Vilnius tree adapter reads coordinates, taxon, trunk diameter, height, condition and survey date. It checks each downloaded page against the list of inventory IDs. Matching uses reciprocal nearest neighbours in LKS-94 within 4 m, with a 1 m margin to the next candidate. Matched trees retain their map ID. In ambiguous groups the city positions supply the visible trees and the metric lists the competing IDs. Building and water conflicts are counted. The model derives crown dimensions where they are missing and uses a deterministic planting pattern only in woodland components without individual records. [Municipal tree inventory and coded fields](https://gis.vplanas.lt/arcgis/rest/services/Interaktyvus_zemelapis2/Zaliasis_Vilnius_public/MapServer/117)
- Views use summer foliage. Recorded species select a shared growth form. Tree height, stem diameter, crown width and position each carry their own evidence status. Individual branch shapes, leaf colour, the density of foliage and the soil pits on paving are illustrative. Unclassified ground uses a subdued grey material. Raw files, service dictionaries, access dates and SHA-256 receipts stay in the external cache. Municipal geometry is published in LKS-94 (EPSG:3346) and requested in WGS84 (EPSG:4326). Redistribution terms for the municipal services are unverified.

## December 5, 2026 measurements

Areas below are hectares. “Reserved” includes buildings, water and street infrastructure, including estimated street widths. Each square metre contributes once to the ground budget.

| Detailed scene | Scene area | Reserved | Classified land | Of which municipal gap fill | Unknown | Cover polygons |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Central pilot | 239.34 | 112.36 | 54.79 | 10.34 | 72.20 | 2,221 |
| Lazdynai and the Television Tower | 105.52 | 24.64 | 59.14 | 21.87 | 21.74 | 1,218 |

| Scene | Lawn | Meadow | Woodland | Other classified surfaces |
| --- | ---: | ---: | ---: | ---: |
| Central pilot | 15.23 | 21.25 | 12.87 | 5.43 |
| Lazdynai and the Television Tower | 21.74 | 13.67 | 22.29 | 1.44 |

| Scene | Rendered records, including stumps | With species | With observed height | Synthetic positions | Ambiguous OSM positions | Building or water conflicts omitted |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Central pilot | 12,304 | 9,445 | 11,491 | 22 | 435 | 207 |
| Lazdynai and the Television Tower | 9,352 | 7,510 | 8,530 | 92 | 311 | 19 |

In the western inventory, 481 pine records pair 40, 60 or 175 m heights with stems 2–10 cm across. Their raw heights remain accessible for review. The Vilnius adapter flags a height over 75 m, or a height of at least 35 m that exceeds 300 stem diameters. It uses a matched map height when available, otherwise a stem-based visual estimate.

Near the Gediminas Avenue camera, 13 records in the test window identify small-leaved limes from 4.52 to 8.31 m tall. A browser pick on OSM node 5167401488 showed a 6.54 m surveyed lime, a 15 cm stem, an estimated 3.4 m crown and an April 21, 2026 survey date. The December snapshot includes individual surveys from different years. The full list of competing IDs and the areas for every material in square metres are in each scene's metrics.

## Equal-camera captures

Each pair uses a 1,280 × 800 viewport with buildings and place labels hidden. Side-by-side comparison

| Location | Elevated | Pedestrian |
| --- | --- | --- |
| Gediminas Avenue | Before · After | Before · After |
| Neris embankment | Before · After | Before · After |
| Lazdynai courtyard | Before · After | Before · After |

## Buildings-off recognition

One independent model reviewer saw the final three pairs under anonymous IDs, without place names, a city hint or a candidate list. The avenue and riverfront were identified by type. The reviewer described the Lazdynai court as a wooded park path. Grass, the unmarked walkway, pale trunks and conifers were visible, but the views gave too little context to identify residential access. The river bend, waterside walk, road and bridge supported the embankment answer. Square tree pits, regular spacing, paving and crossings supported the avenue answer. This gives 2/3 intended place types and 0/3 exact places. Human recognition remains unmeasured.

The eye-level Neris capture also retains a small dark triangular break at the upper path. It is visible in the baseline. The roughly 10 m ground elevation grid limits the shape of the bank and the fit of narrow structures to the slope.

## Runtime checks

The same local Chrome session rendered each camera at 1,280 × 800. The table gives median milliseconds per rendered frame during small reciprocal zooms, including a one-pixel synchronous WebGL readback. Each pass used ten alternating zoom inputs. Each cell uses the resulting rendered frames after two warm-up samples. These short measurements apply to this machine and camera, with buildings hidden.

| Location | Elevated before / after, ms | Pedestrian before / after, ms |
| --- | ---: | ---: |
| Gediminas Avenue | 6.8 / 8.1 | 8.5 / 6.8 |
| Neris embankment | 6.1 / 8.4 | 7.6 / 3.8 |
| Lazdynai courtyard | 3.6 / 5.5 | 4.4 / 5.6 |

The pilot and west scenes produced identical scene hashes with the same configuration, code and cached source snapshot on regular and offline builds. The layer controls retained the selected camera, restored the building count and cleared the inspection when a selected tree was hidden. Both the old bundle and the new bundle passed a real pointer-picking check. The viewer made zero external network requests during those checks.

## Terrain colours and Cathedral Square

The December 5, 2026 palette represents dry summer daylight. Roads, paths and ground-cover polygons use shared sRGB swatches. Asphalt is dark graphite, granite setts are a lighter mixed grey, and pedestrian slabs are pale mineral grey. Fine aggregate, staggered stones and wider slab joints remain visible at pedestrian height. Dedicated cycle surfaces use muted brick tones. On five mapped sections of Gediminas Avenue the cycle lanes have lighter granite setts. Shared pedestrian routes retain their mapped surface. The city's street standard and its description of the avenue informed these choices. [Street design standard](https://gatviustandartas.vilnius.lt/wp-content/uploads/2022/02/Vilniaus-miesto-savivaldybes-gatviu-infrastrukturos-standartas.pdf#page=70) · [Gediminas Avenue cycle lanes](https://vilnius.lt/naujienos/gedimino-prospekte-2-metru-plocio-dviraciu-takai)

The square has a single pale slab field, grey granite borders and muted rose historical inlays. The outline comes from OSM relation 5361117. We traced the major bands from the national ORT10LT 2024–2026 orthophoto, viewed December 5, 2026 in EPSG:3857 and stored as WGS84 longitude and latitude. Go Vilnius identifies the pink paving as a trace of former buildings. The band alignments are derived. Colours, widths and individual slab sizes are visual estimates. The scene ships the interpreted lines and paints them locally. Elsewhere, squares without a mapped finish use a simple slab field. Where a walking route shares the mapped square paving, the harness clips its visible strip at the square edge and preserves the selectable route through it. [National orthophoto](https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer) · [Go Vilnius, The Magic Map](https://www.govilnius.lt/api/files/5e7ab895bed3b271000408f0/EN%20The%20Magic%20Map.pdf#page=22) · [Paving configuration](../configs/vilnius-paving.json)

The Neris uses a muted grey-green. Mown grass has a cooler green than meadow grass, woodland has a darker ground layer, and the species-based crown colours sit above them. The foliage cutouts keep the crown colour at the skyline, including in the distance haze. Unknown ground has a neutral grey-green base. These colours and the daylight balance are artistic estimates. Actual moisture, seasonal changes and individual stone colours are outside the inputs.

Seven matched browser captures compare the same scene data and cameras across the two renderer versions. The Totorių junction shows the actual sett-to-asphalt seam at 25.2823289° E, 54.6866523° N. At the square the rose and grey bands remain visible on both sides of the bell tower's shadow. With buildings hidden the field continues across the pedestrian route. This was a visual check with a known location. The earlier blind recognition results above remain the latest independent trial. Four locations before and after · Buildings hidden and two avenue views · Full Cathedral Square view

## Terrain at district boundaries

The tile exporter unions clipped pieces of the same land-cover feature before assigning it to tiles. Parcel
rasters include neighbouring polygons in their texture margins. Elevation windows carry three extra lattice
nodes, and a coarse terrain mesh retains fine samples at its perimeter. The 500 m boundary tested between
an eight-by-eight parent and its eastern leaf had 103 matching positions, zero measured height difference
and a maximum normal-component difference below 0.000001.

The Vilnius configuration selects the cached Skadi mosaic outside detailed elevation grids. A weighted
correction fades over 120 m from their boundaries. Source receipts and the fallback method are in
`terrain.city_lattice.outside_coverage`. The detailed city's elevation lattice retains its 9.6 m spacing.
The castle slope has a [local lidar shading patch](TERRAIN-DETAIL-NORMALS.md).

On December 6, 2026 Chrome was checked at 1152 × 736, 13:00 city time. The same game cameras covered the
tower and east lawn, two outlying neighbourhoods, and the steep transition at the eastern edge of the
riverside scene. The city base and streamed tiles used only local assets. The packed scene contains
250 tiles. The largest render tile is 0.57 MB gzipped. Districts outside detailed building coverage
show the mapped land use and street network at close range. Matched game views

## Water level against detailed terrain

A white band ran along the far bank of the Neris in Žvėrynas, seen from 906 m at 54.6886, 25.2620. It was sky.
The river's level is **estimated** from the city terrain: `level.elevation` is 86.846 m, and its `evidence`
reads "Estimated from local terrain, not a gauge reading". The water and its bank walls stand on that terrain
(about −20 m in the scene frame). The detailed tile's ground comes from the municipal lidar. Inside and along the
river it stands 7–9 m higher (−11 to −13 m), probably because the lidar has few ground returns over water and the
grid is interpolated across the river. The tile's ground over a water surface is cut away (land-cover class
`submerged`). The camera therefore looked through the cut, under the far bank's lip, at the sky.

Since December 8, 2026 the game closes that opening with a wet-bank wall per tile (`tileBankSkirt` in
`game/src/hydrography.js`). Where the tile's ground stands above the water at a shoreline, the wall runs from just
under the water up to the tile's ground. `?bankSkirt=0` turns it off, for comparison. Leaves and HLOD parents
both get the wall. At 54.6886, 25.2620 the opening's magenta pixels went from 336 to 0 from 906 m, and from 327 to 0
from 1800 m.

The proper fix belongs to the scene generator. It should build the cut-out, the water surface and its level from
the same terrain. Either the detailed grid is lowered to the water level inside the surface polygons, or the
level is estimated from the detailed grid's bank heights. Until then, the game's wall is a stand-in for the true
bank.

Evidence: `docs/evidence/ux-mobile/REPORT.md` section 35.

## Tile edges against the base terrain

White seams while loading were sky seen through the step between a tile's ground and the base terrain beside it.
The base is discarded under a drawn tile (`game/src/base-layer.js`, `updateMask`). Until the neighbour across an
edge is drawn, the step stays open and rays pass under the tile's edge into the discarded base. At 54.6886,
25.2620 from 3200 m, L1:1,0 stood at −4.0 m on its edge at x = 1000 m, against −14.0 m for the base.

The step comes from the generator's rule, not from a datum offset. `harness/base_layer.py` `conform` shifts
Skadi by the median tile difference (recorded `offset_m` 0.0, spread 0.05 m). Only the nodes at the coverage
boundary and on exposed tile edges match tile heights. Every other node under a tile takes "the lowest tile height
within half a step minus 0.6 m", on a 100 m grid. The rule keeps the base from poking through a tile, but the game
also shows the base beside a tile whose neighbour is not drawn yet. Over 3200 interior samples at 25 m (Old Town
Neris from 900 m), tile minus base was:

| Slope | Samples | Median | p90 | Median relief within 50 m |
|---|---|---|---|---|
| under 1° | 1202 | 2.18 m | 4.81 m | 1.05 m |
| 1–4° | 1307 | 2.85 m | 6.12 m | 1.80 m |
| 4–11° | 508 | 4.39 m | 8.70 m | 3.60 m |
| over 11° | 183 | 5.89 m | 11.49 m | 5.34 m |

The step follows the local relief, with a correlation of 0.88. After the rule's own prediction (relief + 0.6 m) it
leaves a median 0.31 m. A datum offset would be about constant over flat ground; this is not. The Neris level
(previous section) is a separate cause. There the water level was estimated from coarse terrain while the lidar is
interpolated across the river. So these are two generator fixes, not one:

- the base should match tile heights along every tile edge, not only exposed ones;
- the water level should come from the detailed grid's banks.

Since December 9, 2026 the game closes the step with a **tile edge skirt** (`game/src/edge-skirt.js`). It is
**synthetic geometry**: a strip in a neutral earth colour (`EDGE_SKIRT_COLOR`) along the tile's square.
- Height: it spans from 1 m under the lower of the tile and base heights up to the higher one, so it closes both
  signs.
- Where it is built: segments under 0.3 m of difference are skipped, as are edges over water (the bank wall closes
  those) and a parent's edges outside its leaves.
- Where it is drawn: each vertex carries a point 25 m beyond its edge and one 10 m within it. The strip is
  discarded where the base is masked beyond (a drawn neighbour has taken over, so the strip never stands as a fence
  between two drawn tiles). It is also discarded where the base is not masked within: near the detailed coverage
  border the base still covers the step, so nothing stays drawn along that border for good.
- Heights: the tile height is the one drawn, after the coverage blend (`blendElevation`).
- Step and cost: 5 m on a leaf, doubling per HLOD level (10 m on L1, 20 m on L2). That is at most about 800
  triangles and 90 kB per tile (positions, normals and the two clip points).
- Memory: the strip is not counted in the tile's cost. At the four captured views it came to 0.8–1.3 MB in all,
  for 6–11 tiles, before the parent step was coarsened; that is the stated bound. It is built on the main thread
  when a tile is added. At 4 × CPU it took p50 1.2 ms per leaf and at most 3.7 ms per parent, measured at load
  4.8–9.2, so the figures are provisional until a quiet run.
- To compare: `?edgeSkirt=0` turns it off.
