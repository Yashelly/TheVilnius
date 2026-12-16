# Transport stops

Open the Vilnius street atlas and choose a boarding platform under **Transport stops**. The map centers on its blue point and shows the platform inspector. **Open street in 3D** takes the selection to pedestrian height. Detailed scenes have the same platform picker. Choose **Night** to inspect the separate area, passenger display and advertising illumination. In a scene with the city clock, Day selects noon and Night selects 22:00 local time. The platform lights also follow the clock through dusk and dawn.

## Construction and coverage

The December 5, 2026 build produced 1,599 platform records across 21 districts. The municipal inventory contributes 1,326 records within the boundary. Of these, 1,229 (92.7%) have a platform-level match in the December 4 service schedule. There are 1,370 records with dated GTFS service and 1,438 with an OSM boarding point. Sixty-six records have candidate matches awaiting review. Counts include unresolved records that could describe the same physical stop. The district report includes counts by equipment state and IDs for follow-up. District coverage

| Input | Use and limits |
| --- | --- |
| Municipal stop register | Platform codes, coordinates, shelters and types, seating, bins, passenger displays, area lighting, pads and pull-in bays. The layer serves EPSG:3346 positions as WGS84. It contains planned installations and undated inventory observations. [Municipal layer](https://opencity.idvilnius.lt/gis/rest/services/Transportas/Transportas_public/MapServer/7) |
| JUDU schedule | Direction, individual stop ID and routes serving the platform on the configured service date. In this feed the municipal code appears in the stop URL. Code strings retain their leading zeros. [JUDU open data](https://judu.lt/atviri-duomenys/) |
| OpenStreetMap | Boarding nodes, road axes, mapped platform surfaces, shelter outlines and individual equipment tags. Eighty-six platform records have matched shelter outlines. A matched shelter replaces the ordinary building model at that OSM way. [Geofabrik Lithuania extract](https://download.geofabrik.de/europe/lithuania.html) |
| JCDecaux GEO | Active Vilnius bus-shelter furniture codes, positions, operator photographs and frame illumination. The build associates 364 advertising fixtures with 344 platforms. Generic street billboards and citylights are excluded. [Public furniture map](https://geo.jcdecaux.lt/en/search) |

The adapter checks metric distances in EPSG:3346 and road-axis crossings. It joins GTFS by code within 65 m or by matching name within 18 m. Boarding nodes need a consistent name within 42 m or a position within 3 m. Competing candidates within 6 m of one another in match distance remain unresolved. Advertising furniture needs a unique platform within 14 m and a 5 m lead over alternatives. Shelter polygons use an 18 m search. Municipal equipment values take precedence. Missing values can be supplied by an individual OSM tag or mapped fixture. The inspector identifies the source and flags conflicting OSM values. A planned display remains absent until a newer observation establishes installation.

Positions and recorded attributes are source observations. Cross-source links, district counts and outline dimensions are derived. Roof and frame dimensions, unrecorded finishes and curb offsets are estimates. Timetable graphics, illumination intensity and advertising artwork are synthetic. The city asset specifies the sources and two reviewed appearances. Each detailed area opts in with `transport_stops_file`. The scene extends point features of kind `platform` with `platformVersion: 1`. Existing scenes retain their earlier stop renderer. Raw source files and checksum receipts stay in the external cache. [Vilnius stop configuration](../configs/vilnius-stops.json)

The external cache records acquisition at 23:44 UTC on December 4 (December 5 in Vilnius). The municipal GeoJSON SHA-256 is `ceb44b3d0fca641cd5360234f4d35bb668900cd4ceae5f1eaff9fbbfaa34bb07`. The active furniture JSON SHA-256 is `d6f14fdd37a16217927ab18b3fb46b13864e4df69a4a9cadd870b05d8a806412`. Both source queries are publicly readable and leave redistribution terms unspecified. The generated source manifest also records the GTFS and OSM receipts.

## Field references and game review

| Platform | Source and visual check |
| --- | --- |
| Vinco Kudirkos aikštė **0210** | The operator image shows a long shallow canopy and a dark advertising frame at the end. The scene uses a flat glass canopy, waiting bench, separate stop sign, passenger display and illuminated poster. [Operator photograph](https://jcdgeostorage.blob.core.windows.net/frame/VIL10758BS-D1-A.jfif) · Day · Night |
| Alberto Goštauto st. **0222** | The inventory records a bench, bin and area lighting at an open boarding point. The sign and timetable identify the stop beside the river. Day · Night |
| Paukščių takas **1635**, **1636** | Each side has its own ID, direction and advertising fixture. At 1635 the operator image shows the blue-edged bus sign, open front, narrow arched roof, ribs and end poster. Its mapped shelter measures about 4.5 × 1.5 m. [Operator photograph](https://jcdgeostorage.blob.core.windows.net/frame/VIL00764BS-F1-A.jfif) · 1635 by day · 1636 at night |
| Ryto st. **1607**, **1608** | Both platforms have shelters. The empty municipal lighting fields are supplemented by the OSM lit tags. Only 1608 carries the planned passenger display record. 1607 by day · 1608 at night |
| Additional night controls | At **0226** the poster emits light while area lighting is recorded absent. **0431** records area lighting as absent and has no matched poster. At **1605** area lighting is unknown. All three are independently selectable. 0226 · 0431 · 1605 |

The municipal street tiles also retain 13 mapped platform lines. The 1,599-platform count refers to boarding points. Detailed scenes additionally retain mapped boarding islands where available.

Both reference photographs were inspected on December 5, 2026. Their publisher files were last modified on January 18, 2024. The capture dates are unknown. Original posters appear only on the linked operator site. A stable fixture code selects original game artwork.

With buildings and platform names hidden, the central stop retains a shallow straight roof, separate sign and passenger display. The residential stop retains its arch, ribs, bench and end panel. Both read as boarding locations. These are developer observations at known camera positions. Independent identification of the district or street is unmeasured. Center · Lazdynai

## Reproduce

```sh
npm --prefix game run build
./city build vilnius
./city build pilot
./city build west
./city build vilnius --offline --output /tmp/vilnius-offline
./city street-coverage vilnius --offline
./city preview vilnius
```

With the preview running, use `node game/scripts/check-stops.mjs --url http://127.0.0.1:8765`. It selects the central platform on the atlas, opens 3D, checks nine individual platforms and captures both lighting states. A separate transition opens Antakalnio žiedas platform 1118 outside the detailed scenes. External resource requests fail the check. The browser check also opened the standalone pilot and west previews using `--pilot-url` and `--west-url`.

The normal build and the cached rebuild of the same constructor snapshot matched byte for byte across 927 city files, including both manifests, and both files in each standalone control area. All 42 central and 14 western platform features matched their municipal tile records exactly.
