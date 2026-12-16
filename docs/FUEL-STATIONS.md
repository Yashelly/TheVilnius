# Fuel stations

In Survey mode, open **Fuel stations** in Mada, Ozas or Panorama to see a forecourt at street-block scale. The full Vilnius game also draws stations between detailed districts. The city owns the network profiles and source inventory. The same constructor supplies the geometry in both views.

## Discover and build

```sh
./city fuel-stations vilnius --offline
./city build mada --offline
./city preview mada
./city build vilnius --offline
./city export-tiles vilnius --out generated/vilnius-tiles
./city base vilnius --offline
./city preview vilnius
```

The discovery command regenerates the [derived inventory](../configs/vilnius-fuel-inventory.json). It reads OSM nodes, closed ways and multipolygon relations tagged `amenity=fuel` from the external Geofabrik cache and clips the inventory to the municipal district union. It skips construction and folds a same-network point inside an already recorded fuel footprint into that site. Each row keeps the OSM ID, mapped location and the model origin in WGS84. The inventory includes SHA-256 receipts, the extract timestamp, source URLs and terms. OSM is © OpenStreetMap contributors, ODbL 1.0. The municipal boundary service does not specify a redistribution licence in its layer metadata.

For another city, configure the municipality's `inventory` sources and `fuel_stations_file`. The latter names the derived inventory and supplies network palettes, references and optional identity corrections keyed by OSM ID and the original labels. Run discovery before building the city. A standalone district can reference the same profile. The game reads the compiled scene and uses local geometry for the lettering.

## Vilnius snapshot

The December 3, 2026 extract yields 106 sites. The [network profile](../configs/vilnius-fuel-stations.json) assigns appearances to Neste (29), Circle K (21), Viada (18), Baltic Petroleum (10), EMSI (9), Alauša (7), Jozita (4), ORLEN (4), Saurida (1) and Stateta (1). Skulas and A. Lingės each have one site with a neutral forecourt. The list describes mapped sites at the snapshot date. Operating status was not individually surveyed.

Two station names disagreed with the map's brand field. The operators list Ukmergės g. 130 as Jozita and Savanorių pr. 121 as Baltic Petroleum. The inventory preserves the original brand and the correction source on both rows. [Jozita directory](https://jozita.lt/degalines/) · [Baltic Petroleum directory](https://balticpetroleum.lt/degalines/bp-degalines)

## Geometry and review

- **Observed** — mapped location, address and station identifiers where present. Operator directories and exterior references inform the network profiles. Examples include the [Viada exterior](https://www.viada.lt/author/viada/) and [Alauša exterior](https://www.alausa.lt/apie-mus/).
- **Derived** — for 81 sites a nearby mapped roof supplies the long axis and dimensions of a rectangular canopy. Matching uses proximity, so ownership and irregular roof edges remain uncertain. For 24 sites the model fits the combined envelope of the mapped fuel building. A detailed scene gives the host footprint one architectural treatment. It records conflicting hosts in its metrics.
- **Estimated** — one site has a compact island centred on the mapped site. Clearance, pump count, supports, the shop portion of a combined envelope, and sign position use shared dimensions. **Synthetic** — finish colours, lettering, display bars and hoses. The pylon carries no retail prices.
- **Game camera** — Circle K at Mada has a broad pale roof and red-orange fascia. Neste at Ozas has a shorter blue-green canopy with open sides and separate pump islands. Viada on Ozo Street has a red roof and white band. An adjacent building partially obscures its pylon from the review angle. Circle K · Neste · Viada

The tiled city build contains 16 distinct station models in the detailed districts and 90 in the surrounding base layer. Their OSM IDs are disjoint and together cover all 106 inventory records. The game-camera check on Ukmergės Street confirmed that a base-layer Jozita appears when approached. Local terrain and road textures are coarser there. City game view
