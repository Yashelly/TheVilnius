# Žirmūnai and Antakalnis riverfront

The two detailed scenes connect the centre and Šnipiškės with southern Žirmūnai, Tuskulėnai and the eastern bank around Antakalnio Street. The atlas registrations follow the earlier detailed scenes so those scenes retain their primary geometry, architecture and terrain.

| Scene | WGS84 bounds | Coverage |
| --- | --- | --- |
| `neris-riverfront` | `[25.292, 54.689, 25.317, 54.708]` | Lower Žirmūnai and Sporto Street, T. Kosciuškos and Antakalnio streets, both Neris banks, Žirmūnai Bridge, Šilo Bridge and Minties Street |
| `neris-west-link` | `[25.283, 54.698, 25.292, 54.708]` | Rinktinės Street, the Minties Street connection, and the back of the Šnipiškės blocks |

The Pilot and Neighbor boundaries abut the new scenes. Their GRPK shells win for 18 reviewed OSM outlines across the two sources, including renamed and multipart footprints. The atlas suppresses a shell only if its configured GRPK hosts are actually loaded. Separate builds keep the full OSM outlines. In the atlas, the later scenes supply uncovered portions of a mapped road or path. The earlier stretches keep their feature IDs and rendering metadata. This preserves the Šeimyniškių, T. Kosciuškos, Rinktinės, Tuskulėnų and Minties street connections across scene boundaries.

## Church of St Peter and St Paul, 13 December 2026

The city uses the [same recipe](../configs/vilnius-peter-paul-architecture.json) as the small Antakalnis precinct scene. One mapped footprint carries the two bell towers, nave, crossing and drum. The standalone scene supplies the camera and stays outside the city detail list. The red roofs and light front are visual estimates. The neighbouring courtyard retains its own roofline. See the game views and evidence and riverfront inventory.

## Bridges and water

| Crossing | Mapped geometry and modeled assumptions |
| --- | --- |
| Žirmūnai Bridge | Outline `422271676`, four-lane road `98430420` and walkways `1274707029` / `1274707031`. The lane-derived carriageway width is 12.8 m. Both approach roads and the parallel paths join the deck at their mapped endpoints. [OSM bridge outline](https://www.openstreetmap.org/way/422271676) |
| Šilo Bridge | Outline `463695100`, roadway segments `98385405` / `1225925732` and walkways `248365933` / `610032463`. The five-lane carriageway width is estimated at 16 m. Different lane assignments on each end follow the respective OSM way. [OSM bridge outline](https://www.openstreetmap.org/way/463695100) |

The bridge grades interpolate between the terrain samples at the bridgeheads. A 0.1 m modeled deck lift gives the paved surface and its approaches a consistent profile. Vertical clearance, pier dimensions and railings have no independent survey in this scene. The bridge profiles identify where the street meshes belong. Municipal lamp positions on the crossing are checked against the outlines, with unresolved mounts withheld by the existing lighting rules. [Lighting mounting procedure](STREET-LIGHTING.md#mounting-evidence-at-structures)

Neris surface relations `968968` and `3678462` dissolve inside the riverfront boundary. The joined polygon retains the mapped shoreline and the openings beneath both bridges. The common visual water plane uses the Pilot and Tuskulėnai lidar water estimates, with an approximate upstream gradient of 0.33 mm/m east and 0.14 mm/m north. The altitude datum and gauge agreement are unverified. The city base terrain follows the shared plane below the river wherever a coarse grid cell overlaps the mapped water. This keeps coarse ground below the detailed surface along tile edges. Outside this extent, existing local water planes and navigation evidence retain their original scope. The ferry route and directed channels keep their own geometry and source identifiers. [Pilot area sources](../configs/pilot.json) · [Tuskulėnai terrain and riverfront](TUSKULENAI.md)

## Sources and massing

Bounded OSM API source acquisitions are dated December 5, 2026 at 20:39 UTC for both areas. The geometry is WGS84 (EPSG:4326). Building area computations use Lithuania TM (EPSG:3346). Heights use available OSM height and storey tags or the shared massing estimates. The building fabric uses existing plaster, brick and housing-estate families. Mapped roof attributes take precedence over family estimates. The Žirmūnai sector uses flat-roof slab and point-block cues, and the older Antakalnis fabric uses varied pitched roofs over low and mid-rise footprints. Individual roof finishes and facade openings remain illustrative. [OSM attribution and ODbL 1.0](https://www.openstreetmap.org/copyright) · [Roof recognition procedure](BUILDING-FABRIC.md#roof-recognition-review)

Mapzen Skadi provides terrain for the added areas. The input mosaic samples at one arc-second and represents small retaining walls, channels and pavements approximately. The merged atlas feathers only the added terrain toward earlier lidar within 90 m of compatible seams. Existing lidar elevations retain precedence. Tree, mowing, stop and lighting placements come from the linked municipal sources and the OSM layers. Public GIS access does not establish redistribution terms. The two source receipts give the acquisition metadata, digests and URLs. [Mapzen elevation source and terms](https://registry.opendata.aws/terrain-tiles/) · [Vilnius GIS](https://maps.vilnius.lt/lt)

The inventory matches 31 education features in the main scene and four at the west link using the citywide catalog, including kindergartens, schools and university buildings. The registered fuel profiles match three structures in the main scene and one in the west link. The catalog matches no ornamental fountain in either extent. [Education exterior profiles](EDUCATION.md) · [Fuel-network profiles](FUEL-STATIONS.md) · [Fountain inventory](FOUNTAINS.md)

## Rebuild and review

```sh
./city build neris-riverfront
./city build neris-riverfront --offline
./city preview neris-riverfront
./city build neris-west-link
./city build neris-west-link --offline
./city preview neris-west-link
```

The city release uses the canonical atlas, tile, base and package commands. These run from sources already verified in the cache once an online build has acquired them.

```sh
./city build vilnius --offline
./city export-tiles vilnius --out generated/vilnius-tiles --no-bake
./city base vilnius --offline
./city street-coverage vilnius --offline
python3 deploy/pack_scene.py generated/vilnius-tiles deploy/vilnius-tiles.zip
bash deploy/build.sh
```

Coverage, seam measurements and geometry checks

The two-bridge route samples city arterials with transit stops, two shared-path bridge crossings, and quieter neighbourhood streets along the opposite bank. Its continuation north follows Antakalnio Street and the riverside path. The detailed connection beyond the northern edge toward the next Antakalnis traffic window remains for a separate review.

Chromium review uses the usual oblique cameras with labels hidden. The Šilo and Žirmūnai bridge cameras show asphalt, lane lines, approach roads and light paving along the deck edges. The eastern bank view shows pitched Antakalnis street fronts behind the riverside trees and flat estate roofs across the river. The Rinktinės camera shows courtyard wings, low pitched ranges, and the longer flat roofs closer to the arterial. The roofs are legible at the reviewed scale, with exact colour and pitch unverified for ordinary buildings. Both banks · Šilo Bridge · Žirmūnai Bridge · Antakalnio Street · Rinktinės Street

The buildings-off capture retains the Minties junction, the cycleway colours and parallel carriageways. It is an internal check with the location known. At night, the running surfaces and stop approaches below both bridges receive lighting from nearby ground poles. The deck lighting remains sparse because 16 unresolved mounting positions across the two spans have no rendered optical heads. The coarse terrain produces a tall, simplified bank edge where the mapped land meets the estimated water surface. Minties junction without buildings · Šilo at night · Žirmūnai at night

The two standalone builds contain 1,449 and 278 building footprints respectively. Build receipts record the scene hashes for the local configuration and source snapshot.

The same 425 m atlas camera was checked with the base terrain enabled and disabled. Both views show continuous water below Žirmūnai Bridge. The enabled run loaded the rebuilt base mesh with 64 adjusted nodes. Atlas with base terrain · Atlas without base terrain

## Banginis street connection

The `banginis-link` scene closes the 77 m north–south gap between the riverfront's northern limit and the Banginis Retail Park detail. Its WGS84 bounds are `[25.29665, 54.70793, 25.30425, 54.70877]`. The small overlaps preserve the mapped diagonal approaches at the two seams. The scene covers neighborhood access from J. Kubiliaus, V. Nagevičiaus and S. Žukausko streets to the existing retail blocks. Terrain comes from the same Skadi grid as the two neighboring scenes. The bounded OSM API acquisition dates to December 5, 2026 at 21:17 UTC. The scene uses the shared mixed-context roof estimates for 22 mapped building outlines and includes 30 road segments, 51 paths and nine crossings. The normal and offline scene and source-receipt files match byte for byte.

```sh
./city build banginis-link
./city build banginis-link --offline
./city preview banginis-link
```

The `banginis-connection` view looks across the narrow source window from the southern approach. The adjacent riverfront and Banginis details supply the street frontage beyond this view in the atlas. The next northward continuity review starts past the existing retail park boundary.

All seven target road and path IDs reconstruct across the gap in the packed scene. The full atlas camera shows the wide flat retail roof, adjoining pitched roofs, and the courtyard paths between the blocks. With buildings hidden, the carriageway and its side-street junctions remain visible. Reviewers knew the location. The capture logged one nonfatal `isReady` error during viewer initialization and produced both images. Atlas roof review · Atlas streets without buildings

## Local city review, 13 December 2026

The riverfront now imports the mapped Sapieha Palace from its original study. The western link uses the mapped Rinktinės 50 relation for the district offices. The inner court remains open. See the district review and evidence.
