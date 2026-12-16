# Vilnius street atlas

Open the municipality, choose a district, then zoom or click a street. Green points are signals, rust points are signs and blue points are boarding platforms. Click a point for the source and placement evidence. Repeated clicks cycle through co-located faces. **Open street in 3D** uses the selected point or map centre. **Detailed scenes** includes landmark areas and fifteen street studies. In a street study, switch between the elevated camera and eye level or hide buildings and names.

```sh
npm --prefix game run build
./city build vilnius
./city preview vilnius
./city build vilnius --offline
./city street-coverage vilnius --offline
node --test game/tests/*.test.js
.venv/bin/python -m unittest discover -s tests
```

## Coverage and sources

The December 3, 2026 OSM replication snapshot supplies 3,854.942 km of roads and 3,213.358 km of mapped paths inside the 21 district polygons. The city atlas alone matches both denominators within 2 m by OSM way ID and category. Mapped widths cover 22.667 road km, lane counts 768.809 km and surfaces 2,880.749 km. The established cross-section estimates supply missing widths. The audited excluded ways comprise 523 proposals, 69 under construction, nine raceways and 69 area polygons. Routes can use mapped linear paths through squares. The district report includes raw unmatched metres, affected ways, control counts and a shared-node access probe per district. District evidence

| Object in the atlas | Count | Evidence |
| --- | ---: | --- |
| Municipal signal heads | 6,023 | Surveyed points retained from 6,124 records after status, removal and boundary checks. Types include pedestrian, cycle, vehicle and shared heads. |
| Estimated signal heads | 31 | One illustrative roadside head at a mapped controlled location lacking a nearby surveyed head. The 35 m proximity rule is an estimate. |
| Signal-controlled locations | 1,474 | OSM junction or crossing observations. A control point may represent several physical heads. |
| Explicitly mapped signs | 35 | OSM sign code on a node or way. A sign on a way needs an estimated roadside position. |
| Signs derived from controls | 305 | OSM stop or give-way nodes. Exact mounting and facing can be unknown. |
| Estimated speed-limit signs | 382 | A lower tagged limit begins on a connected street with the same mapped name. The road attribute supplies the value. The sign face and its mounting are estimated. |

The municipality serves layer 4 in WGS84 on request. The importer keeps existing and confirmed new records, excludes rejected or dismantled objects, and retains the available source ID, purpose, support, installation date and rotation. An unknown rotation has a schematic orientation in 3D. Lens, post and plate models are synthetic. Signal phases are outside this version. Layer metadata leaves redistribution terms unspecified. [Municipal signal inventory](https://zemelapiai.vplanas.lt/arcgis/rest/services/Sviesoforai/Sviesoforai_redagavimas/MapServer/4) · [JUDU open data](https://judu.lt/atviri-duomenys/)

ID Vilnius documents a municipal inventory of more than 60,000 signs. A reusable public download of those faces was unavailable during the study. OSM is the working sign source. The adapter can also read a documented WGS84 GeoJSON point export via the city configuration's optional `sign_register`. Supply `url`, external cache `key`, `terms`, `id_field`, `code_field` and an optional numeric `bearing_field`. Each face needs a distinct source ID. A unique cross-source match requires the same code, positions within 1.5 m and orientations within 15 degrees. Ambiguous records retain their identities. [City inventory description](https://idvilnius.lt/projects/techniniu-eismo-reguliavimo-priemoniu-informacine-sistema/) · [OSM attribution and ODbL terms](https://www.openstreetmap.org/copyright)

## Travel checks

**Choose two points** finds the shortest permitted distance for walking, cycling or driving. Each endpoint projects onto a nearby eligible edge within 55 m. The result gives the off-network offset at each end. Route edges use shared OSM node IDs, one-way and mode tags, mapped barriers and turn relations. Parallel carriageways and grade-separated lines meet only at shared nodes. The game treats restricted destination or customer access conservatively for public through trips. Dismounting and timed access changes require a future multimodal or time-dependent model. Distance routing uses the confirmed access and direction data. An estimated sign does not change the graph.

- **Station to retail.** For the December 4 GTFS service day, walk 57 m from the railway entrance towards Stotis J, board 1G at 07:07 and arrive at Žaliasis tiltas at 07:20. Walk another 440 m to the mapped main entrance of CUP. The GTFS boarding and alighting positions differ from the selected pavement by 4.2 m and 3.9 m. The scheduled segment uses the trip shape. Steps on the CUP approach limit accessibility. [Railway entrance study](references/stations-and-museums.md) · [CUP entrance](https://www.openstreetmap.org/node/4075632570) · [Schedule source](https://www.stops.lt/vilnius/vilnius/gtfs.zip)
- **Outer interchange.** At Antakalnio žiedas, routing from platform 1017 via 5483 to 5485 produces walking legs of 66 m and 230 m. The longer second leg follows the mapped pedestrian connections. Off-network offsets are approximately 2–5 m. Game capture
- **Graph and seams.** The built-city test exercises a walk through an interior junction in each district. Longer public walking and driving checks join the station area to Antakalnis. The bicycle check uses the mapped cycle facility at each end. Regression fixtures cover a separated grade crossing, modal restrictions, one-way endpoint projection and turn restrictions via nodes and ways. [Routing tests](../game/tests/street-routing.test.js) · [Built-city checks](../game/tests/street-atlas.test.js)

## Rebuilding and reviewing

The version 2 city index references 525 spatial street files, an overview, one routing graph, dated transit data and ten version 1 detailed scenes with their own source manifests. Each street fragment belongs to one file. File bounds encompass the whole fragment, including ways crossing a grid edge. Rendering fetches local files for the current map extent. The routing worker reads the graph on the first trip request. Local 3D views outside detailed areas use flat ground. Source downloads and receipts remain in the external cache. The game uses local HTTP only after construction. A clean offline rebuild and a normal build of the same constructor and configuration produced identical bytes for all 549 referenced files, including the index, manifests and graph. The browser checks blocked external requests while opening the city, picking signs and signals, switching to 3D and displaying both journeys. Source receipts and city index checksum

Fifteen street studies have paired buildings-off captures, including second blocks in Old Town, wooden Šnipiškės and the Lazdynai estate. Green Bridge and King Mindaugas Bridge use the modeled deck elevation for the camera and carry roads and paths across the water. Signs lose their readable faces in blind mode. These captures record visual checks. Independent recognition of these fifteen pairs and resident place identification remain unmeasured. The earlier central study recorded three of three street families recognized and zero of three exact places. Street study captures · [Earlier recognition results](STREET-SPACE.md#buildings-off-recognition)
