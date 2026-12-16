# Justiniškės · Taikos courts and Rygos Street

The [estate window](../configs/justiniskes-estate.json) follows the tower at Rygos g. 17, the Taikos school grounds and the northern housing courts west to the bypass. The eastern edge meets the [market window](../configs/justiniskes.json). The market and its roof recipe stay there. The original study was standalone. Both areas now belong to the integration branch.

From a checkout set up as in Run locally, use a dedicated external cache. The example uses the trial path. Choose your own unused sibling directory for an independent run. Allow for the national OSM extract even for this small window. The 12 December run used 370.4 MB of source data including the district boundary.

```sh
export CITY_CACHE="$HOME/Library/Caches/vilnius-tycoon-codex/sources"
nice ./city build justiniskes-estate
nice ./city build justiniskes-estate --offline
nice ./city export-tiles justiniskes-estate --out generated/justiniskes-estate-tiles --strict-tile-budget
nice ./city preview justiniskes-estate --port 8930
```

Open the printed game URL for the standalone scene. For the [reviewed tiled view](http://127.0.0.1:8930/?scene=/generated/justiniskes-estate-tiles/scene.json&survey=0&profile=low&time=12:00), use the same server. Survey mode offers local viewpoints. See the trial report for measurements and the numbered views for comparisons.

## Detail review · 12 December 2026

Both current area configs begin at 54.7145 south. Earlier standalone and city trial figures below refer to their original revisions. The current [roof study](references/justiniskes-detail.md) and review with paired views cover the towers on either side of the centre and the Taikos, Pelėdos and Sietuva schools. The local fabric files supply the individual roofs and frontages. The market keeps its original shared recipe.

Use the commands in the review to reproduce both scenes with the aligned extracts. The premise inventory includes institutions and fixtures. The sign proposals are reference data only. The isolated business-signs trial stopped in wall-strip selection.

**Render size.** The render target is 1.57 MB of gzip per tile (`COMPRESSED_BUDGET` in `harness/scene_tiles.py`), not raw bytes. The review compared raw bytes with it. The standalone east -1,0 tile is 1,531,892 bytes raw but 286,990 gzip. In the city bundle the leaves holding the five detailed buildings are 0.29–0.48 MB gzip. The Pelėdos frontage trial was dropped for taking west 0,-1 to 1.61 MB raw, which is about 0.3 MB gzip and well under the target, so the frontage can be reconsidered on its merits.

## Sources and interpretation

The [bounded OSM download](https://api.openstreetmap.org/api/0.6/map?bbox=25.199,54.7145,25.2219,54.72495) on 12 December 2026 (the city integration's trimmed bounds; Codex's standalone trial used 54.7116 as the south edge) supplies full building outlines, paths, streets and mapped tags. [Geofabrik Lithuania](https://download.geofabrik.de/europe/lithuania.html) at 11 December 21:21 UTC supplies the network baseline and supports lighting and platform matching. Both are © OpenStreetMap contributors under [ODbL 1.0](https://www.openstreetmap.org/copyright). Education, filling station and fountain catalogues retain their 3 December snapshot. The [municipal polygons](https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Vilniaus_miesto_ribos/MapServer/1) supply the boundary. All bounds and scene features use WGS84 (EPSG:4326). Area and length comparisons use LKS-94 (EPSG:3346).

[Mapzen Skadi](https://registry.opendata.aws/terrain-tiles/) provides an interpolated ground surface from N54E025, with [attribution by dataset](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). The estate has no LiDAR height measurements. [Register addresses](https://data.gov.lt/datasets/1351/) and [building register points](https://data.gov.lt/datasets/2838/) supplement mapped use under CC BY 4.0. The municipal tree, mowing, stop, lighting and water layers are clipped or matched at build time. The source table gives all endpoints, terms and transfer sizes. Several redistribution terms remain unconfirmed. Follow the [public data review](PUBLIC-DATA-TERMS.md) before publication.

**Observed** attributes include source outlines, tagged storey counts and inventory positions. **Derived** results include footprint matches, rendered terrain, coverage and duplicate handling. **Estimated** values include the estate context, finishes, untagged flat roofs and the 51.2 m height of [Rygos 17](https://www.openstreetmap.org/way/60597763), from 16 mapped storeys at 3.2 m. **Synthetic** features include fallback massing, facade repetition, occupied windows and seasonal water effects. Visual impressions in this guide are internal assessments.

## Estate and services

The local [fabric entry](../configs/vilnius-justiniskes-estate-building-fabric.json) selects the existing estate family. With the trimmed bounds the scene holds 458 buildings: 410 have flat and 48 have shed fabric roofs. Scene heights comprise 161 estimated and 297 synthetic values. The shared rules select 198 brick and 181 panel buildings (Codex's standalone trial with the south strip counted 569). Those counts describe model assignments. Individual construction materials and roof equipment have no field verification.

- **Fuel.** [Circle K](https://www.openstreetmap.org/way/592456824) and [Neste](https://www.openstreetmap.org/way/1274642719) on Talino lie south of the trimmed edge: in the city they belong to Viršuliškės blocks, and the Talino view moved out with them. In Codex's standalone trial they used the shared [network references](../configs/vilnius-fuel-stations.json). The broad red-edged canopy and smaller blue one distinguish the forecourts. Pump and sign placement is illustrative. The [EMSI construction outline](https://www.openstreetmap.org/way/1527433123) receives no operating station model.
- **Education.** Four kindergarten sites cover Berželis, Justinukas, Pelenė and Žilvinėlis. Five school-tagged sites include Taikos, Vyturio, Pelėdos, Mykolo Biržiškos and the Dancelita dance studio. No higher education site was found. Nine teaching footprints match the catalogue, including the edge of relation 967440 with its centre outside the box. A school tag on a studio does not establish a separate school building. The [shared references](../configs/vilnius-education-profiles.json) use Bajorėlis for low kindergarten wings and Pilaitė Gymnasium for classroom bands. Three school polygons retain interior courts.
- **Water.** One [mapped fountain candidate](https://www.openstreetmap.org/way/431943101) has a narrow rectangular outline. The summer scenario uses a generic central jet. No dated operating evidence, basin material or reviewed local spray pattern was found in the catalogue.
- **Lighting.** The [operator and municipal review](../configs/vilnius-night-lighting-profile.json) and area inventory supply zero architectural lighting records. The inventory describes supports and cannot establish floodlight direction. Window lights and street pools are separate effects. Of 951 street positions, 946 have freestanding supports and heads. No railing lights were confirmed. Four bridge mounts remain unresolved. One position conflicts with building 1180909804 and stays suppressed.

## Atlas joins and rollout

District 8 gains a potential 1.553 km² of detail beyond the production rectangles. Their combined rectangles would cover 76.0% of the district. Actual atlas integration remains untested. Inside the Viršuliškės window the new scene has 86 intersecting shells, 55 road and 193 path features. The Helsinkio window has two shells, nine road and 22 path features. These spatial counts do not prove equal IDs. Preserve the existing [deck and walkway definition](../configs/helsinkio-bridge.json) on later integration. No new shell intersects the market rectangle. Šeškinė lies over a kilometre east.

The street family tested here is the residential collector with school paths, filling station access and a grade-separated bypass crossing. The ten municipal platforms all match GTFS. Local linework matches 31.925 road km and 49.855 path km within rounding. The district row describes the standalone build set. Next test the eastern extension through Sietuva and the market edge, especially walking access from boarding points. The municipal rollout file remains unchanged under the area-only trial.

## City integration · December 12, 2026

The area joins the city on `harness/justiniskes-estate` (not in main). Its south edge is trimmed to 54.7145, a 50 m overlap with Viršuliškės blocks. It is listed last in `configs/vilnius.json` `details`, so Viršuliškės blocks and the Helsinkio bridge window keep the buildings at both seams. The eastern strip to 25.2335, with the market window, is the next area.

- **Sources.** The trimmed bounds took 8.34 MB once: the OSM extract 3.71 MB, municipal mowing pages 1.40 MB, tree pages 3.00 MB, cover and water relations 0.23 MB. The online and offline builds give the same scene (SHA-256 6eed8198…).
- **City bundle.** `./city bundle vilnius` ran all seven steps with status 0 in about 15 min, with a peak RSS of 2.9 GB. Its record is in bundle-run.json.
- **Leaves.** The city has 297 leaves, up from 289. The 8 new leaves weigh 19–97 k vertices and 0.6–4.3 MB each; the heaviest leaf in the city is still 4,3 (468 k, 19 MB), within the phone budget.
- **Seams.** No building id is placed twice in the tiles. No two distinct footprints overlap by half the smaller one across the Viršuliškės and Helsinkio seams (276 buildings checked).
- **Levels.** Near-ground maps exist for all 297 leaves, the 8 new ones included. Massing (M1, M2, landmarks, canopy) covers the area's buildings (20 of 20 sampled).
- **Coverage.** Detailed areas only, without the municipal atlas: Justiniškės road coverage rose from 8.4 % to 53.6 % of 51.3 km, and paths from 8.3 % to 56.7 %. The city's detailed road coverage rose from 507.0 km to 531.6 km. The data is in street-coverage-before.json and street-coverage-after.json, built from the main checkout's 170 built areas plus this one.

### The eastern strip joins the city

The eastern strip (`justiniskes-east`, built by Codex) is listed after the estate. Its south edge is aligned to 54.7145.
- **Sources.** The download took 5.19 MB once: the OSM extract 2.53 MB, tree pages 1.70 MB, mowing pages 0.94 MB, relations 0.02 MB.
- **Market roof.** The reused market recipe needed a sturdier roof triangulation: one retry on an outline snapped to 1 mm. Outlines that triangulated before are unchanged.
- **Area build.** 179 buildings, the same as Codex's standalone; the offline rebuild is identical.
- **City bundle.** Seven steps with status 0 in about 9 min, with a peak RSS of 2.75 GB. The record is in bundle-run-east.json.
- **Leaves.** The city has 300 leaves. The 3 new leaves (-3,-6, -4,-5, -4,-6) weigh 29–109 k vertices and 1–5 MB each; the heaviest leaf in the city is still 4,3.
- **Seams.** No id is placed twice. The east strip shares 11 footprints with earlier areas, each placed once. On the estate seam, 6 shared ids go to the area holding the centroid: 4 to the estate and 2 to the east strip (relation 967440, way 126111339). On the south seam, Viršuliškės blocks keep 5. No twins among the 152 buildings along the east seams. *Corrected on 12 December: this line first said 7 footprints, 3 kept by the estate and 4 by Viršuliškės blocks. That was a miscount; ownership is identical in the bundles before and after the detail pass.*
- **Levels.** Near-ground maps exist for all 300 leaves. Massing holds 20 of 20 sampled buildings.
- **Coverage.** Justiniškės roads went from 8.4 % with neither area, to 53.6 % with the estate, to 69.7 % with both; paths from 8.3 % to 56.7 % to 75.5 %. The city's detailed roads rose from 507.0 km to 531.6 km to 547.2 km. The data is in street-coverage-after-east.json.

**Buildings-off recognition: not reviewed.** There is no way to hide buildings at a chosen camera: `?blind=roads` replaces the camera, and the survey toggle does not carry into the game view. The review is owed once the game offers that.

## Gameplay review

Frames 1–3 show how the tower, lower bent slabs and school wings enclose open space. Frame 2 also shows an overly uniform grey surface near the sports grounds. Frame 3 preserves the opening within [Pelėdos](https://www.openstreetmap.org/relation/967370) beside the lower [Justinukas wings](https://www.openstreetmap.org/way/62220458). Frames 4–5 show separate fuel canopies and the raised crossing. With buildings hidden, frames 7–9 retain the branch paths, paired service loops and bypass alignment. Small dark panels remain on the forecourt. Exact place identification by residents and pedestrian routing have not been tested.

At 22:00 the road approaches carry visible light pools while the central crossing stays darker (10–11). The dry strip in frame 6 becomes a pale water surface in frame 12. Jet detail is weak at block scale. Compare the same camera poses before accepting changes to these families.

## Original eastern trial · market and Sietuva

[Justiniškės East](../configs/justiniskes-east.json) covers the municipal district east of 25.2219, from 54.71465 to 54.72495 and out to 25.233251. This adds 0.442898 km² within NR 8. The rest of the 0.838459 km² rectangle lies in adjacent districts. The 274 m gap before the Šeškinė scene belongs to Šeškinė and Pašilaičiai. The Matulaitis church window stays 243 m south. The overlap with Viršuliškės is about 39 m deep.

From the setup above, keep the same external cache in every shell. On a new machine use your own directory. The first east build uses the existing citywide cache. Repeat with --offline. The last two commands exercise the pair in estate-first order and serve the local views.

```sh
export CITY_CACHE="$HOME/Library/Caches/vilnius-tycoon-codex/sources"
nice ./city build justiniskes-east
nice ./city build justiniskes-east --offline
nice ./city export-tiles justiniskes-east --out generated/justiniskes-east-tiles --strict-tile-budget
nice ./city build justiniskes-estate --offline
nice .venv/bin/python docs/evidence/codex-justiniskes-east-2026-12-12/check_seam.py
nice ./city preview justiniskes-east --port 8930
```

Open the [east tiles](http://127.0.0.1:8930/?scene=/generated/justiniskes-east-tiles/scene.json&survey=0&profile=low&time=12:00) or the [joined pair](http://127.0.0.1:8930/?scene=/generated/justiniskes-east-pair/scene.json&survey=0&profile=low&time=12:00). The pair uses the untrimmed estate at c4a5756. Review frames show plain fallback ground. Orthophotos and near-ground class maps await city integration.

**Market and housing.** The 12 December 2026 [OSM window](https://api.openstreetmap.org/api/0.6/map?bbox=25.2219,54.71465,25.233251,54.72495) supplies observed outlines and tags. [The existing market recipe](../configs/vilnius-justiniskes-architecture.json) binds once to way 28666571, retaining the operator references, three parallel roof rows, the annex and the 4.8 m estimated ridge height. The standalone market window remains independent. The [17-storey tower](https://www.openstreetmap.org/way/60597764) rises above lower blocks to the north. Its 54.4 m height is an estimate. Flat roofs follow 142 fabric outlines and shed roofs another 34. The market and two filling stations have authored treatments. The local [estate entry](../configs/vilnius-justiniskes-east-building-fabric.json) uses the existing family rules. The report records Skadi, service layers, dates and terms.

**Discovery.** Five kindergarten site points cover Vilija, Aušrinė, Pasakaitė, Žemyna and Saulėgrąža. The three school-tagged sites are Sietuva, Jono Pauliaus II and the parish kindergarten-school. No higher education site or ornamental fountain was found in the clipped catalogues. Six kindergarten outlines include way 37942778 which crosses the east boundary. Three school outlines include the [three courts of Sietuva](https://www.openstreetmap.org/relation/8444750). The [existing stadium study](../configs/sietuva-stadium.json) supplies the playing-field ID. Its independent stadium model remains there. The shared education references described above apply to the low wings and classroom bands.

The [Neste site](https://www.openstreetmap.org/way/60558651) at Rygos 2 uses the separate [canopy](https://www.openstreetmap.org/way/496318828). [EMSI](https://www.openstreetmap.org/way/60609015) at Laisvės 80B uses the fuel building itself. The [network profile](../configs/vilnius-fuel-stations.json) draws blue/green and orange/blue fascia cues respectively. Pumps, lettering and interior arrangement remain illustrative. Three estimated signage records cover two Norfa buildings and Rimi. Housing windows and street lighting are separate. No architectural floodlighting is confirmed.

**Street rollout.** The Rygos and Taikos approaches connect residential courts, school paths, market boarding points and service access. Ten municipal platforms match GTFS. The coverage extract measures 17.352 road km and 28.903 path km for east. The paired scenes match 77.82% and 87.63% of the district network respectively. With buildings hidden the divided junction, curved collector and filling station loop remain distinguishable. Independent recognition and boarding access are open. Next check the south margin after the planned estate trim, then the Laisvės corridor in the adjacent districts.

**Joining and rebuilding.** Six shared shells receive a single owner. All 13 road and 22 path crossings align at the cut. The pair audit retains all 24 same-ID parcel continuations and shows local lawn/meadow differences. Recheck the resulting building IDs instead of relying on the legend count. After changing bounds on this revision, use a fresh area stage directory and compare the terrain, receipt and scene bounds. An offline hash match alone can repeat stale geometry.
