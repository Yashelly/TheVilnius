# Street lighting

Open a street in 3D and set **City time** to 22:00. Entering a time pauses the clock. Select real time, 60× or 600× to resume. A fresh session opens at the current city date and time. Real time returns to the wall clock. Explicit screenshot times and transport scenarios use the configured reference date. The time carries between 3D views in the same browser tab. Click a shaft or lamp head for its position evidence, height, appearance and colour. The **Street lights** control switches the illumination and the lenses together at fixed exposure.

## Athletic field lighting in Vingis Park

The Vingis Stadium review adds four freestanding floodlight banks as parts of the athletics track. The clearance check compares the mast positions with buildings, deck outlines and operator positions. No attached lights are inferred. Support locations are estimates from the aerial view. The authored lens material follows the night cycle. Pole heights, optics, operation and fixture counts are illustrative. This is separate from the operator street inventory and does not simulate pitch illuminance.

## Rebuild and reuse

```sh
npm --prefix game run build
./city build pilot
./city build west
./city build vilnius
./city build vilnius --offline
./city preview pilot
```

A configured area references a lighting specification through `street_lighting_file`. The specification supplies the regional street extract, ArcGIS URLs and field names, colour and material dictionaries, local appearance references, reviewed crossings and clock settings. The harness compiles a common metric city layout before clipping to a district or tile. A standalone scene carries a version 1 `street_lighting` feature collection. The municipal atlas has a separate spatial index of lighting files, loaded for local 3D views. Requests at runtime stay local.

Each point records a lighting inventory or inferred position. A position can represent a freestanding shaft, an attached fixture or an unresolved mount. Its `heads` array represents emitters. Positions, mounting heights, bearings and colour each carry their own evidence. The daytime model estimates shaft taper, brackets and optics. The current snapshot has no per-head photometric distribution files or measured illuminance values. Irradiance and fixture dimensions are visual approximations.

## Sources and evidence

- The operator's point service supplied 61,137 WGS84 positions requested from its LKS-94 layer. The construction survey supplied 45,361 records and the street colour service supplied 16,709 records. The importer checks page counts and unique object IDs. Original pages, retrieval times, requests and hashes stay in the external cache. Layer metadata leaves redistribution terms unspecified. [Positions](https://maps.vilniausapsvietimas.lt/arcgis/rest/services/VA_taskai_gedimams_II_new/MapServer/0) · [Construction survey](https://maps.vilniausapsvietimas.lt/arcgis/rest/services/DBO_Cinkuotos_atramosv2/FeatureServer/0) · [Colour map](https://www.vilniausapsvietimas.lt/gis-vilniaus-gatviu-apsvietimo-spalvu-temperaturu-zemelapis/)
- A reciprocal one-to-one match within 1.3 m transfers a construction record. An explicit height such as H-6M gives a derived nominal height. Other designations retain their original text. The importer supplements positions with mapped OSM street lamps. A reciprocal match within 1.5 m can contribute tags. Ambiguous close records do not supply mounting attributes. [OpenStreetMap terms](https://www.openstreetmap.org/copyright)
- A fixture with a mapped colour temperature uses that value. A named street match within 26 m can supply a 2700, 3000 or 4000 K category. These operator categories cover both installed and planned equipment. Other fixtures use estimated family colours. The operator describes ambient-light switching and night dimming. The game uses solar elevation and a synthetic late-night dimming curve. [Operating practice](https://www.vilniausapsvietimas.lt/naujienos/uab-vilniaus-apsvietimas-nuolat-rupinasi-elektros-energijos-taupymu/)
- The February 2012 Gediminas Avenue photograph shows a flared base, paired brackets and hanging shades. The July 2014 Lazdynai photograph shows a shallow bowl on a shorter upright beside a stair path. Both informed original geometry. Extending an appearance along a street or to similar paths is an estimate. [Gediminas Avenue photograph](https://commons.wikimedia.org/wiki/File:Gedimino_avenue_(8178157737).jpg) · [Lazdynai photograph](https://commons.wikimedia.org/wiki/File:Lazdynai,_Vilnius,_Lithuania_-_panoramio_(17).jpg) · [City lighting standard](https://gatviustandartas.vilnius.lt/wp-content/uploads/2023/03/Vilniaus-Miesto-Apsvietimo-Standartas.pdf)
- The city documented directional LED lighting near Tymo Market in June 2017. The reviewed reconstruction associates that report with an OSM zebra on Maironio Street and a nearby surveyed pole. The association, aiming and colour are estimates. The crossing head mounts at an estimated 6.25 m on a support with a 10.4 m nominal designation. The city describes a 6–6.5 m mounting range for this installation family. A general lit-crossing tag records nearby illumination. [Crossing optics and mounting height](https://vilnius.lt/naujienos/vilniaus-pesciuju-perejose-modernus-ekonomiski-sviestuvai) · [Installation report](https://vilnius.lt/naujienos/dovana-vilniui-moderniai-apsviesta-maironio-gatves-pesciuju-pereja-2) · [Mapped zebra](https://www.openstreetmap.org/node/12355180717)

Only explicitly lit ways qualify for estimated placement. The constructor searches within 1.5 km for the same OSM highway class with at least two measured gaps of 12–65 m on one side. It uses the median spacing and lateral offset, skips nearby existing points, and assigns stable way-based IDs. Unknown lighting and lit ways with no usable analogue are counted by way midpoint. These are counts of mapped ways, independent of street length. The external derived spatial database is indexed by the source checksums, configuration and compiler. District builds can reuse the same layout.

## Mounting evidence at structures

The common city import checks observed lighting positions against closed OSM bridge outlines before learning spacing or cropping. On a deck, a mapped lamp mount, a matched construction designation with nominal height, or a reviewed designation for that particular bridge can establish the fixture family. A lit crossing or an opaque construction ID alone leaves the mount unresolved. Bridge positions do not supply ordinary street spacing. The constructor skips inferred poles on bridge-tagged ways and inside deck outlines. Bridge coverage depends on the mapped geometry.

On White Bridge, 72 construction matches with the designation `INDIVTILT` are within 0.47 m of the deck edge. The reviewed night photograph shows lights in the railing. The renderer models each as a small lens at an estimated height of 1 m. Green Bridge has 12 globe-cluster supports and 20 unresolved positions. King Mindaugas Bridge has eight supports with a nominal height designation and 157 unresolved positions. The latter records alone leave open whether the lights serve the pavement, structure or another purpose. [White Bridge reference](references/bridge.md) · [Road bridge references](references/road-bridges.md)

Each detailed build also checks the actual above-ground building polygons, including courtyard holes. An intersecting freestanding fixture keeps its coordinates and ID, gains a `buildingConflict` reference and produces zero geometry and illumination. A mapped wall fixture within 0.6 m of its wall can remain. Unverified twin lanterns use 1.2 m of facade clearance for their estimated 1.12 m brackets. Bridge fixtures use the separately mapped deck. The atlas lighting tiles inherit the detailed-scene conflicts. Outside the detailed footprint coverage the atlas cannot assess building collisions.

On Gediminas Avenue, 16 surveyed positions fall inside building `building-grpk-0b87b2b8-6a62-405c-9c41-b6be13b1c6a1`. Seven more are within bracket reach. All 23 had inherited the avenue's twin-lantern model. The placement check retains these records for review. The type of fixture installed on this facade is unknown. To review a new installation, compare shaft count, head count and unresolved positions, then inspect the daytime silhouette and the nighttime light at the same site. Gediminas Avenue roof · White Bridge railing

## Visual and data checks

| Area | Operator positions | Additional OSM positions | Estimated positions | Total mounting positions |
| --- | ---: | ---: | ---: | ---: |
| Municipality within district polygons | 61,067 | 155 | 3,924 | 65,146 |
| Central pilot | 2,923 | 3 | 301 | 3,227 |
| Lazdynai west scene | 957 | 0 | 25 | 982 |

The operator’s envelope query returned 1,001 candidates for Lazdynai. Filtering those WGS84 positions against the exact configured bounds retains 957. The municipal scene contains 63,465 freestanding supports and 63,816 modeled light heads. The legacy metric `poles` counts all inventory and inferred positions. Use `freestanding_supports` for the shaft count. The construction survey supplies a unique record for 41,442 of the mounting positions. The districts report includes counts of unknown ways and missing analogues. District coverage

The renderer instances pole components by spatial cell. Each head contributes a directional footprint to an irradiance texture sampled by the street, sidewalk and marking materials. Separate modeled decks have their own textures. Surface detail follows the underlying material, and water receives no street irradiance. The solar clock uses the date, scene coordinates and Europe/Vilnius time zone, with gradual switching around twilight.

Run `node game/scripts/check-lighting.mjs --url http://127.0.0.1:8765` against the local preview. The check captures the same elevated and approach cameras by day, at twilight and at night, then switches lamps off without moving the night camera. It also checks accelerated time, atlas navigation and external requests. Captures and frame measurements

On the Apple M4 Pro, the same 300 m approach in the central pilot recorded a p95 frame interval of 16.7 ms at noon and 22:00, with maxima of 238 and 239 main-pass draw calls respectively. These measurements used headless Chrome with ANGLE Metal and a 1050 × 772 game canvas at DPR 1. In the Green Bridge comparison, turning the lamps off darkened the sampled deck pixels and left both sampled river pixels unchanged. The direct scene and municipal tiles agree on every lighting record in the central pilot and in Lazdynai. Day route · Night route · Green Bridge comparison

The initial offline atlas rebuild matched all 927 files published in that snapshot. After the mounting review, the lighting tiles agreed with all ten embedded detailed scenes. The separate offline pilot and west builds reproduced the lighting records in their embedded scenes.

## Natural daylight

Run `./city daylight vilnius` before building the viewer to refresh the city's hourly satellite snapshot. Use `--date YYYY-MM-DD` for a historical UTC day. The external cache retains the original response and acquisition receipt. An offline run uses the matching cache edition. Each city config supplies its WGS84 origin, bounds, IANA time zone, satellite product and scenario date. Vite bundles the generated city profiles, including for previously exported districts within those bounds.

The panel reports sunrise and sunset at the scene centre and global horizontal irradiance in W/m². The renderer uses direct normal and diffuse horizontal irradiance for the sun and sky. Hourly values are interpolated between adjacent samples. The last sample applies for up to one hour. Outside coverage, brightness follows solar elevation. Display intensity, colours and exposure are estimates. One satellite grid cell represents the city. Buildings and local horizons can change actual street-level light. [Satellite radiation variables and providers](https://open-meteo.com/en/docs/satellite-radiation-api) · [Solar equations and horizon convention](https://gml.noaa.gov/grad/solcalc/calcdetails.html)
