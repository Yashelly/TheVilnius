# Užupis neighbourhood scene

The detailed scene covers the Vilnelė bend, the artists’ quarter and its immediate residential blocks. It retains mapped building footprints, roof shapes, roads, paths, trees, water and local public art. The camera presets make the Angel of Užupis, the Art Incubator, St Bartholomew’s Church, the old residential fabric and the river approach directly playable.

## Build and preview

```sh
./city build uzupis
./city preview uzupis
./city build uzupis --offline
```

The area uses the Skadi elevation grid for terrain rather than requesting additional municipal LiDAR. Its OSM footprints are read at construction time and packaged into the local scene; the game does not request GIS services at runtime. The final camera configuration was rebuilt from the external cache on December 5, 2026.

## Sources and interpretation

- OSM supplies the mapped building outlines, river corridor, paths, roads and the public-art points. Building height, wall and roof details without mapped values are assigned by the local historic and mixed fabric zones; these families are illustrative. [OSM attribution and ODbL terms](https://www.openstreetmap.org/copyright).
- The Angel’s public location is OSM node [1616746326](https://www.openstreetmap.org/node/1616746326). The sculptural form follows the cited Go Vilnius public description and visible silhouette; exact figure, column details and orientation remain estimates. [Go Vilnius · Angel of Užupis](https://www.govilnius.lt/visit-vilnius/places/the-angel-of-uzupis).
- The Art Incubator is attached to mapped way [77809503](https://www.openstreetmap.org/way/77809503). The Church of St Bartholomew is mapped as [way 81426541](https://www.openstreetmap.org/way/81426541). Both use mapped footprints and heights inferred by the area builder; interior and detailed façade surveys are not included.
- The building-fabric context changes from historic to mixed at approximate WGS84 zones in [the local configuration](../configs/vilnius-neighbourhood-building-fabric.json). Zone edges are construction aids rather than legal neighbourhood boundaries.

The area snapshot has 246 building features and 1,167 geography features. The OSM coordinates use WGS84; source downloads remain in the external cache. The snapshot date is December 5, 2026. Skadi attribution varies by contributing dataset; see its [attribution record](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Linked photographs are visual references only and are not bundled or redistributed. All 26 shared ordinary buildings use matching fabric families. The 27th shared footprint is Paupys Market, which uses its custom courtyard-roof model instead of ordinary building fabric.

## Camera and roof review

Use the normal oblique views with labels hidden. The Angel camera shows its tall column and winged figure against the surrounding block. The ordinary residential view is centred on mapped roof outlines near Užupio Street rather than the wooded slope. The bridge and river preset keeps the foot crossing and river approach in frame.

- Angel of Užupis at gameplay scale
- Residential roofs and courtyards
- Vilnelė bridge and river bend

Review the roof silhouette and surrounding block with the [roof recognition procedure](BUILDING-FABRIC.md#roof-recognition-review). The images are visual checks; independent resident recognition has not been measured. OSM path geometry, ordinary façade openings and uncatalogued roof structures are not a detailed survey.
