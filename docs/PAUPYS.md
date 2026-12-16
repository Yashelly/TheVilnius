# Paupys neighbourhood scene

The playable scene covers the southern approach to the Paupys redevelopment, its Vilnelė edge and the mixed residential and commercial blocks around Paupys Market. It includes 227 building features and 836 geography features from the December 5, 2026 snapshot. The Market’s mapped courtyard and its roof are the local architectural focus; nearby ordinary buildings retain the configured office, market and mixed fabric families.

## Build and preview

```sh
./city build paupys
./city preview paupys
./city build paupys --offline
```

The area uses the cached Skadi elevation grid instead of acquiring additional municipal LiDAR. OSM building and geography features are converted into the versioned local scene during construction. The viewer needs no GIS service at runtime. OSM features use WGS84 coordinates and are kept in the external cache; Skadi attribution varies by contributing dataset, as recorded in its [attribution record](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Architectural photographs are visual references only; originals are not included in the scene.

## Paupys Market and provenance

Go Vilnius’ Google Maps link for Paupys Market resolves to approximately `25.30290842, 54.67860756`, within the inner courtyard of OSM building relation [10546998](https://www.openstreetmap.org/relation/10546998). The actual mapped outer building has an inner ring measuring about 570 m². An installer account records a glass roof of about 600 m². The model preserves the mapped perimeter shell and places a sloped glass-and-steel canopy inside this courtyard ring. Panes, slope, ribs, posts, façade colours and exact dimensions are estimated at gameplay scale; interior stalls, planted balcony boxes and furnishings are not modeled.

Sources:

- [Go Vilnius · Paupys Market](https://www.govilnius.lt/visit-vilnius/places/paupys-market) gives the public address and place description.
- [Ambrasas Architects · Skaisčiai/Paupys project](https://www.ambrasas.lt/works/skaiteks-1/info?show=selected) documents the architectural project.
- [Structum installer report, September 2020, page 44](https://structum.lt/wp-content/uploads/2022/09/Structum_2020_rugsejis_WEB.pdf#page=44) documents the approximately 600 m² glass structure.
- [OpenStreetMap attribution and ODbL terms](https://www.openstreetmap.org/copyright) apply to the mapped outlines and site features. Original source downloads remain in the external cache.

The area’s market/office transition is an approximate WGS84 zone in [the local configuration](../configs/vilnius-neighbourhood-building-fabric.json), not an administrative boundary. All 26 shared ordinary buildings use matching fabric families. The 27th shared footprint is Paupys Market, which uses its custom courtyard-roof model instead of ordinary building fabric.

## Camera and roof review

The normal market-roof camera keeps the glass canopy and its surrounding block in view. A separate residential preset shows the mapped brick apartment court southeast of the market. Review roof outline and adjoining blocks with labels hidden, following the [roof recognition procedure](BUILDING-FABRIC.md#roof-recognition-review).

- Paupys Market roof and courtyard
- Paupys Market exterior
- Residential fabric and roofs

The captures are visual checks; independent place recognition has not been measured. The roof structure and ordinary façade details are estimates where the mapped sources do not describe them.
