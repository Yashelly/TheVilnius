# Recognizing Vilnius from the street itself

The street experiment asks whether someone can identify a stretch of Vilnius from its ground surfaces, crossings, vegetation and transport infrastructure alone. The previous [street study](CITY-IDENTITY.md) tested building frontages. The new layer runs on every area build. The central pilot has three study sites and a separate comparison between similar arterials.

Equal-scale plans of Gediminas and Konstitucijos avenues, showing carriageways, paths, trees, crossings and platforms

## What survives when buildings disappear

| Pilot stretch | Evidence in the cached map | First features to reproduce |
| --- | --- | --- |
| Gediminas Avenue, between Vilniaus and Totorių streets | Two nearby road segments record two lanes, stone setts, sidewalks on both sides and on-road cycle lanes. Trees form rows along the street. The municipality describes the avenue's lime trees. | Keep the stone carriageway distinct from the paved sidewalks. Align the tree rhythm to mapped points, carry the cycle markings through each verified segment and register pedestrian crossings to their mapped locations. [Road segment](https://www.openstreetmap.org/way/1212686593) · [Municipal tree reference](https://vilnius.lt/naujienos/nudziuvusios-gedimino-prospekto-liepos-bus-atsodinamos-naudojant-pazangius-sprendimus) |
| Konstitucijos Avenue beside Europa Square | Separate one-way asphalt carriageways have three or four tagged lanes near the study point. Tags record designated public-service lanes and trolleybus wires. A separately mapped path includes designated walking and cycling space. Nearby platform nodes identify stops. | Preserve the separation between carriageways, variation at the junction, transit-lane alignment and the side path's relation to the stop. Use the actual sidewalk and path geometries. Check shelter form, lane lettering and wire supports in dated street-level photos. [Carriageway](https://www.openstreetmap.org/way/1099716087) · [Side path](https://www.openstreetmap.org/way/176663512) · [Municipal streetscape photos](https://vilnius.lt/naujienos/pamatykite-kaip-pasikeite-sostines-konstitucijos-prospektas) |

Both plans show 230 × 132 m with grid north up, centered at (25.28145, 54.686913) and (25.27839, 54.69555), respectively, in longitude/latitude. The December 4 pilot OSM extract was projected to EPSG:3346. Road band widths illustrate lane counts. The red line shows a separately mapped designated cycle path. An on-road cycle lane is an attribute of its carriageway and has no independent line in this diagram. Point symbols show mapped features. Within 100 m of the centers the extract contains 57 and 20 tree nodes, respectively. Those circles include adjoining streets and squares. Pilot source snapshot · [© OpenStreetMap contributors, ODbL](https://www.openstreetmap.org/copyright)

## Construction and expansion plan

1. **Build the street from edge to edge.** Keep directed carriageways, lane counts, surfaces, side paths, crossings and stop platforms with stable source IDs. Join surfaces cleanly at intersections. Give a separately mapped sidewalk or cycleway precedence over a schematic strip derived from the road tags.
2. **Add the recurring city details.** Use shared components for paving, kerbs, tree pits, lights, benches and shelters. Place recorded features first. Mark photo-derived or approximate features with their evidence. The city's design manual supplies the general vocabulary. Dated photos and maps establish what is present on a particular block. [Vilnius Street Design Manual](https://gatviustandartas.vilnius.lt/)
3. **Connect appearance to transport.** A marked transit lane, boarding platform and pedestrian crossing should refer to the same places that future routing and passenger access will use. A visible wire indicates mapped infrastructure. The dated service feed determines which vehicles serve the stop. [JUDU open data](https://judu.lt/atviri-duomenys/)
4. **Test both the street type and the specific place.** Start with these two stretches and one verified riverside segment as a third, contrasting case. Hide buildings, names, readable signs and route numbers. Show comparable pedestrian-eye and elevated views. Ask reviewers first to name the place freely and then identify two visible clues. Record “tree-lined central avenue” separately from “Gediminas Avenue.” In a second pass add a similar street as a distractor and use a new block or camera angle to test transfer.

## Implemented on December 5, 2026

The original pilot displayed 1,144 road features at a uniform 4.5 m. The constructor now reads the underlying OSM ways and nodes. This pilot snapshot contains 1,144 road features, 1,032 paths, 2,916 tree points, 165 crossing points and 41 platform features. Each carries its source ID. Indoor and underground geometry stays in the scene data for subsequent transport work. The street viewer shows above-ground features.

An explicit OSM width takes precedence. For roads with a lane count the model allows 3.2 m per motor lane and 1.45 m per tagged on-road cycle lane. Class-based estimates fill remaining gaps. For example, the selected two-lane stretch of Gediminas Avenue has an estimated cross section of 9.3 m. Paving modules, canopy dimensions, striping intervals, trolley wire height and shelter design are schematic. A shelter tag permits a generic unlettered canopy. These components carry the underlying feature ID when selected. The embankment view follows mapped waterside path 4870048 below the parallel road and shared path. Ground elevations come from the pilot's approximately 10 m terrain grid. [OSM lane tagging](https://wiki.openstreetmap.org/wiki/Key:lanes) · [Waterside path](https://www.openstreetmap.org/way/4870048) · [Upper shared path](https://www.openstreetmap.org/way/146626060) · [Municipal embankment project](https://vilnius.lt/projektai/neries-krantine)

## Buildings-off recognition

Three independent model reviewers each saw two unlabeled 1,280 × 800 game captures of one place. The city, street names and candidate lists were withheld. The study disabled building geometry, facade overlays, recognizable bridge superstructures, names and picking. Reviewers first attempted to name the place and then described the street type and visible clues.

| Study site and captures | First identification | Visible clues reported |
| --- | --- | --- |
| Gediminas Avenue · elevated · eye level | Tree-lined urban boulevard. Exact street unknown. | Two rows of trees, paved sidewalks, cycle markings and a zebra crossing. |
| Konstitucijos Avenue · elevated · eye level | Divided urban arterial with public transport. Exact street unknown. | Two carriageways, shelters on each side and a separate reddish cycling strip beside the sidewalk. |
| Neris embankment · elevated · eye level | Urban river embankment. Exact river or street unknown. | Road follows the bend, with a lower waterside walk, a separate cycling strip and the opposite bank. |

Two fresh reviewers then received the city, a shuffled anonymous game view and the same four candidate streets. Each saw one image at a comparable elevated angle. For the held-out west block of Konstitucijos Avenue, the reviewer chose T. Narbuto Street based on the slope, curve and median. For Šeimyniškių Street, the reviewer abstained and mentioned Konstitucijos as a weak guess. Type recognition was 3/3 in the open check. Exact place identification was 0/3 there and 0/2 in the separate corridor check. Human recognition remains unmeasured.

The next identity pass should document the actual median, curb geometry, stop placement and street furniture in dated block-level images. Verify which details distinguish the two transit corridors, add them to the shared component library where appropriate, then repeat the same test from an unused block with Vilnius residents. A recurring lamp or shelter requires evidence for its placement on that particular block. The [municipal rollout](STREET-ROLLOUT.md) tracks this work alongside network coverage.
