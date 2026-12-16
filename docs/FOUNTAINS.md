# Fountains

Open **Survey mode → Fountains** and choose a site. The initial Vilnius survey shows the dry installation. **Preview summer fountains** keeps the camera at the same site and opens the summer scenario. Select the fountain in either season for its mapped position or outline, object ID and references.

## Build a city

1. Configure the city inventory with an OSM PBF and a municipal boundary in WGS84 (EPSG:4326). Set `fountains_file` to the derived catalog path and `fountains_profile_file` to the local review profile. Use the same catalog in standalone districts.
2. Run discovery. It reads `amenity=fountain` nodes, closed ways and multipolygon relations in the municipal boundary. Check lifecycle, access and drinking-water tags before modeling a site. Inspect overlapping point and area records, and keep the original OSM identifiers in any reconciliation.
3. Review representative sites against an operator, a municipal description or an exterior photograph. Key local decisions to stable OSM IDs. Store the observed family and any documented dimensions in the profile. Give the player a camera where the water installation and its surrounding square are both legible.
4. Build the scenes and the viewer. The optional version 1 `fountains` collection travels with the scene. The city tile manifest carries a single collection including sites beyond the detailed districts. The game reads the compiled data locally.

```sh
./city fountains vilnius --offline
./city build pilot
./city build pilot --offline
./city build town-hall --offline
./city build vilnius --offline
./city export-tiles vilnius --out generated/vilnius-tiles
npm --prefix game run build
./city preview pilot
```

The catalog records the snapshot timestamp, source URLs, cache receipts and SHA-256 digests. OSM geometry and tags are © OpenStreetMap contributors under ODbL 1.0. The municipal district dataset supplies the boundary and its metadata gives no explicit redistribution licence. Reference photographs are used for visual review. [City profile](../configs/vilnius-fountain-profile.json) · [Generated inventory](../configs/vilnius-fountains.json) · [OSM terms](https://www.openstreetmap.org/copyright)

## Review the installation in context

| Site | Recognition from the gameplay camera | Source |
|---|---|---|
| Lukiškės Square | A flush granite field with four rows of ten outlets. The equipment supplier gives a 215.36 m² slab and a maximum jet height of 3 m. | [Installer specifications](https://poolservice.lt/project_list/interaktyvus-dinaminis-fontanas-lukiskiu-aiksteje/) |
| Opera and Ballet Theatre | Water spills over a sequence of reddish granite steps. Check that the dry steps and the theatre behind them also read clearly. | [Municipal reconstruction account](https://vilnius.lt/naujienos/atgime-legendinis-operos-ir-baleto-teatro-fontanas) |
| Bernardine Garden | A ring of pulsing jets marks the musical fountain. OSM supplies a point here. The round basin size and jet arrangement are estimates and the surrounding park uses the city base layer. | [Official garden description](https://www.govilnius.lt/visit-vilnius/places/bernardine-garden) |
| Business Stadium Square | Three illustrative streams arch across the mapped basin beside the office frontage. The existing plaza and stairs provide the setting. | [Municipal fountain route](https://neakivaizdinisvilnius.lt/en/routes/in-the-splash-of-the-fountains/) |
| Town Hall Square | An elevated central bowl and surrounding upright jets sit inside a low circular basin. | [Municipal route and exterior photographs](https://neakivaizdinisvilnius.lt/en/routes/in-the-splash-of-the-fountains/) |

The mapped position, outline and explicitly recorded equipment are observed. Placement of procedural parts within that outline is derived. A bowl around a point-only site, undocumented dimensions and finishes are estimates. Water timing and the summer display are illustrative. The catalog does not establish current operation or a complete census. The city's published seasonal list also distinguishes decorative installations from drinking fixtures. [Municipal description](https://vilnius.lt/naujienos/pradeje-veikti-sostines-fontanai-i-miesta-inesa-gyvybes)


## Vilnius verification on 5 December 2026

The 3 December OSM snapshot produced 49 distinct sites, including 24 mapped outlines and 25 mapped points. Two points represent jets in open water and receive no modeled stone basin. The 106-area atlas and its 241-tile game export carry identical fountain collections and five named camera presets. Normal and cached builds produced byte-identical scenes in the central pilot (9 sites), Town Hall (1) and Business Stadium (1). The municipality-wide catalog also reproduced byte for byte from the external cache.

The browser review covered the two seasonal states at all five named sites. Picking the visible installation opened its evidence in the inspector. The same check ran in the streamed game at the Opera and outside detailed coverage in Bernardine Garden. These checks requested only local resources and reported no browser errors. At the Opera the theatre frontage and descending steps share the frame. At Town Hall the central bowl sits on the square's axis with the hall behind it. The park view confirms the fountain's placement and seasonal behavior; the city base supplies only coarse park surroundings.

Run the browser check against a running preview. Each run writes the dry and summer frames and a JSON result under `output/playwright/fountains/<area>/`.

```sh
node game/scripts/check-fountains.mjs --area pilot --site fountain-way-602249083
node game/scripts/check-fountains.mjs --area town-hall --site fountain-way-111866534
node game/scripts/check-fountains.mjs --area vilnius-tiles --site fountain-node-2479779508 --mode game
```
