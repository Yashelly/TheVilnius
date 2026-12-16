# Urban water

Open **Waterways** in the Vilnius atlas and turn on **Seasonal route and piers**. Zoom in and select a shoreline, a waterway or a pier to inspect it. In the central scene choose **Neris ferry at Green Bridge**, then **Open summer ferry scene**. The survey date uses winter daylight. The summer scenario uses 4 June 2026 and shows an electric catamaran on route L1. In **Markučiai Manor**, **Manor pond and stream** shows the impoundment and **Manor stream** follows the adjacent channel.

## Neris at Žirmūnai, 14 December 2026

The river comparison covers a line across the water at 54.72 N. The eastern Žirmūnai configuration combines five fragments of OSM relation 3678462 and the adjoining southern reach on the same estimated water plane. The southern boundary follows the existing Kalnų Park area to avoid introducing a new cut through its river surface. The geometry audit checks for unchanged mapped shoreline, a single surface and no interior holes. The elevation is a visual approximation. No gauge reading or flow measurement is implied.

## Verkiai edge, 14 December 2026

The local river review includes the cut at 25.299 E where the Neris leaves the detailed study. The local base texture uses a muted river tone closer to the shaded surface. The city overview keeps its original palette. A submerged face now extends 10 m below long, axis-aligned river cuts to conceal a low-camera gap over lower terrain. This is a visual allowance, not a measured water depth. The heuristic also covers naturally straight river edges longer than 18 m that meet the axis test. The mesh vertex count, mapped shores and surface levels stay fixed. Different textures remain visible at the boundary.

## Neris bend between Vingis and Žvėrynas, 14 December 2026

The river comparison covers the western turn in the assembled city. The Vingis bank and Neris link studies close two breaks. The latter groups the selected mapped surfaces under the same sloping water profile as the adjacent reach. To check a new join, measure the union, connected components and excess interior boundary length before and after the change, then view both banks and the island at the same camera distances. A single level can still leave a hole where no study supplies a polygon. See measurements and views.

## Building another area

Use the usual construction and preview commands. The following commands build the two examples, the tiled central scene and the municipal atlas.

```sh
./city build pilot --tiles
./city build markuciai-manor
./city build vilnius
npm --prefix game run build
./city preview pilot
```

Append `--offline` to a build to use the verified external cache. With the preview running, the browser review is repeatable with `node game/scripts/check-water.mjs --url http://127.0.0.1:8765`. It also needs the system Chrome and FFmpeg. Use the same input snapshot for an ordinary and offline comparison.

The optional version 1 `hydrography` collection stores WGS84 GeoJSON. The same constructor handles river, stream, canal, drain and ditch axes and mapped water outlines with island holes. Each feature has a role, a water type and a stable `hydroId` for joins between the atlas, detailed scenes and clipped parts. English UI labels coexist with source place names. An area with water gets this layer automatically. Local adapter settings, the summer service and Neris appearance belong to the Vilnius configuration. Additional cameras go in `water_views`. The unextended scene format retains its previous water display.

The atlas intersects OSM ways and assembled multipolygons with the municipal boundary. Detailed scenes use their existing bounded OSM source. Ordering along the source way survives clipping. A mapped river or stream supplies a downstream orientation. Canals require explicit direction. Tidal, intermittent and unresolved directions use neutral moving ripples. Ordinary standing water has small ripples without net drift. Covered and underground channels remain in the data. A basin land-use outline alone supplies no water surface. Widths of line-only channels use a mapped positive width when available, otherwise a type estimate. [OSM river convention](https://wiki.openstreetmap.org/wiki/Tag:waterway%3Driver) · [OSM data terms](https://www.openstreetmap.org/copyright)

For Vilnius, query the water cadastre layers `upes` and `ezerai_tvenkiniai` in LKS-94 (EPSG:3346), requesting EPSG:4326 geometry. Reconcile in projected metres with a 14 m tolerance and at least 80% coverage of the OSM geometry. For surface matches require at least 75% reciprocal cadastral area coverage. Ambiguous matches remain unresolved. Store the source ID, name and category code. A full cadastral name explicitly identifying a lake or reservoir can classify an otherwise unnamed type. Municipal counts refer to clipped feature parts. Cadastre-only reaches and inferred perennial water in retention basins are outside displayed coverage. Raw service responses and retrieval dates are recorded in the source cache and manifests. UETK and VVKD redistribution terms were unverified at review. [UETK](https://aaa.lrv.lt/lt/veiklos-sritys/vanduo/upes-ezerai-ir-tvenkiniai/upiu-ezeru-ir-tvenkiniu-kadastras/)

## Water surface and navigation

The renderer estimates water level from interior terrain samples, excluding islands. Standing water has a horizontal plane. A river uses a gently sloped plane fitted to central elevation samples, capped at 1.5 m per kilometre. These are visual levels. The original ground samples remain available. A shoreline cut in the ground material and a vertical bank face close the gap where coarse terrain intersects the water. Submerged areas, holes and shorelines carry through to tiled scenes.

The water material separates an olive-grey base from the sky tint, ripple normals and directional sunlight. The visual references include a summer view looking down the Neris from the bank, the Green Bridge panorama and the across-river view at White Bridge. Shadows, viewing angle and light change the apparent colour. The palette, glint and drift speed are artistic estimates. Photographs serve as visual references only. [Summer riverbank](https://commons.wikimedia.org/wiki/File:La_Neris_(Vilnius)_(7670904378).jpg) · [Green Bridge](https://commons.wikimedia.org/wiki/File:Green_Bridge_over_the_Neris_River_(4677256383).jpg) · [White Bridge](https://commons.wikimedia.org/wiki/File:Modern_Vilnius_(9654549950).jpg)

The operator's archived summer GTFS supplies a type-4 route, the ordered boarding stops and a published shape. The winter GTFS cached for road transport has no L1. Keep the two service snapshots separate. The builder clips the summer shape to the scene and adjusts it to fit the mapped river with hull clearance. A pontoon's illustrated water position is separate from the published boarding coordinates. Global distance along the route keeps the phase of a single illustrated vessel across clipped reaches. Its speed, hull, pontoons and trip timing are synthetic. The route and stops represent the published 2026 service. The VVKD map confirms navigation on the Neris, and its sign inventory supplies a spatial cross-check. The displayed route is the documented passenger reach. Other waters have unknown navigation status unless evidence is supplied. [JUDU river service](https://judu.lt/en/for-public-transport-passengers/shipping-on-the-neris-river/) · [Dated summer GTFS](https://storage.googleapis.com/download/storage/v1/b/mdb-latest/o/lt-vilniaus-apskritis-vilnius-transport-gtfs-1044.zip?generation=1780535707933374&alt=media) · [VVKD navigation map](https://vvkd.lt/en/inland-waterways/interactive-navigational-maps/)

## Vilnius review, 5 December 2026

The municipal snapshot contains 187 surface polygons and 818 channel parts. Five hundred fifty-eight channel parts (68.22%) carry a downstream direction. The inventory retains 249 underground parts. The OSM inputs contain no explicitly classified canal within the municipal boundary. The canal import, direction and unknown-direction fallback have fixture coverage. Of the UETK records intersecting the city, 31 of 37 lake or reservoir records and 21 of 28 river or canal records matched the map geometry. Coverage, checksums and data checks

The atlas contains all seven L1 stops. The fitted sailing track measures 7.63 km. The operator describes the route as 7.9 km. Twenty of the 52 VVKD signs inside the city fall within 150 m of the published route. Three stops fall in the central scene. Their modeled pontoon centres are 4 m from the illustration's sailing line. The line lies inside the mapped river polygon. Water levels, island holes and the route survive the 500 m tile export. The city atlas and both reviewed detail bundles were byte-identical on normal and offline builds from the same configuration. Run the evidence check with `python -m docs.evidence.check_water /path/to/offline/builds` using the project Python environment.

The fixed quay camera shows a downstream drift through the Green Bridge reach. The summer recording follows the catamaran from the upstream side of the bridge through its span. The modeled deck surface is approximately 6.6 m above the vessel roof at the crossing. Actual bridge clearance depends on deck thickness and measured river stage. The nearby manor camera retains the blue pitched roof, projecting octagonal bay and roof over the timber wing. The pond camera includes the manor block and both near and far banks. The coarse Skadi terrain leaves steep bank faces around parts of the pond. Their heights are estimates. Before · After · Summer crossing video · Night · Pond · Stream · Manor roof

Browser measurements use the same fixed view, viewport, paused civil time, terrain and building data. The legacy pass removes the optional hydrography layer in the browser fixture. The frame intervals include display synchronization. The 36-frame video samples approximately 29 seconds of scene time and plays back at six frames per second. Browser measurements and pier inspection
