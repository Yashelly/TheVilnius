# Žvėrynas and northern Šnipiškės

| Scene | WGS84 bounds (west, south, east, north) | Added area and routes | Gameplay cameras |
| --- | --- | --- | --- |
| `zverynas-blocks` | 25.238, 54.682, 25.270, 54.7025 | About 2.99 km² outside prior detail rectangles. The Vytauto and Kęstučio street grid connects the riverbank, central approaches and Panorama. | `zverynas-roofs`, `zverynas-neris-bridges`, `zverynas-panorama-approach`, `old-zverynas-bridge`, `liubarto-road-bridge` |
| `snipiskes-north` | 25.260, 54.6975, 25.2885, 54.7156 | About 1.64 km² outside prior detail rectangles and the first new area. Kernavės connects local streets to Ozo, Kalvarijų continues north through the prior edge, and the Ozo corridor connects toward Ozas, the arena and Akropolis. | `snipiskes-west-roofs`, `snipiskes-kernaves-houses`, `kalvariju-ozo-approach`, `snipiskes-akropolis-approach` |

## Sources and interpretation

The December 2026 build uses WGS84 OpenStreetMap outlines, roads, paths, crossing and building tags and the existing Vilnius GIS adapters for paving, trees, water and lighting. Content-checked receipts record the acquisition and attribution. Skadi ground is bilinearly interpolated from the roughly one-arc-second WGS84 tile. Its coarse ground and unknown vertical datum limit bank, stair and overpass detail. The 60 m edge taper keeps existing detailed terrain in overlapping areas and blends new terrain into the context layer. Roof forms and timber, masonry and modern facades use mapped attributes where available and estimated fabric elsewhere. [OSM terms](https://www.openstreetmap.org/copyright) · [Terrain and vegetation](LANDSCAPE.md) · [Building fabric](BUILDING-FABRIC.md)

Existing detailed scenes retain their footprints and profile models. Earlier street and land-cover geometries take precedence, with later geometry continuing beyond their extents. Exact existing footprint IDs and 15 and 39 conditioned shell guards resolve duplicate surveys. Fourteen guards specifically reconcile buildings along the Pilot edge after comparison in the tiled atlas. Conflicting earlier records remain when the expected host does not exist in the particular export.

The timber zone covers the historic Žvėrynas grid and the older streets around Kernavės and Giedraičių. The west and north of Šnipiškės include office, estate and mixed fabric. Estimated contexts approximate the urban pattern. Individual plans, materials and heights remain subject to source coverage. [Žvėrynas urban structure and crossings](https://vilnius.lt/rest/assets/ca8f6bb9-9eed-47fe-beba-ff8ed28012b6?download=#page=1) · [Žvėrynas wooden villas](https://www.govilnius.lt/visit-vilnius/places/zverynas) · [Wooden Šnipiškės](https://vilnius.lt/naujienos/vilniaus-skansenas-tampa-medinemis-snipiskemis-bus-kuriama-leto-gyvenimo-ir-medines-architekturos-oaze) · [Kernavės Street walking and cycling connection](https://vilnius.lt/naujienos/vilniuje-pristatyta-nauja-gatve)

## Neris crossings

The west reach uses the named Pilot and Tuskulėnai reference plane to join the existing level at the central transition. This plane is an estimate from lidar profiles in the neighbouring sections. The two road decks preserve their mapped carriageways and connect to their bank approaches. The old Žvėryno crossing uses low steel arches and granite piers. The Liubarto crossing uses long steel girders and concrete supports. The eastern Žvėryno grade reference lies on the through alignment just past the A. Goštauto crossing where Skadi resolves land above the water plane. The grades, bridge details and pier dimensions are estimates. Liubarto uses the mapped lane and footway arrangement available to the build. The municipality described a recently rearranged roadway with wider pavements and a cycle lane. [Žvėryno bridge repairs and dimensions](https://vilnius.lt/naujienos/baigtas-tvarkyti-zveryno-tiltas-nuvalyti-graficiai-nudazytos-fasadines-sijos-sutvarkyta-tilto-danga) · [Liubarto bridge repairs](https://vilnius.lt/naujienos/baigtas-liubarto-tilto-remontas-platesni-saligatviai-dviraciu-takas-ir-naujas-apsvietimas)

The city export takes the reviewed roadway and pedestrian joins for the two bridges. For eight Liubarto-area features already installed in Naujamiestis, the stable IDs and first-seen rendering positions are retained. The municipal lighting resolver marked 51 Žvėryno and 32 Liubarto records as unresolved mount positions. The Žvėryno count includes 15 records within 1.3 m of the deck outline over the river, matched to a deck way and without mapped fixture or construction evidence. One Liubarto record had a resolved pendant style. The unresolved fittings remain without rendered heads. The daytime and nighttime views expose the limits of the coarse Skadi shoreline and the incomplete lighting survey.

## Offline build and preview

```sh
./city build zverynas-blocks --offline --tiles
./city build snipiskes-north --offline --tiles
npm --prefix game run build
./city preview zverynas-blocks-tiles
```

| Scene | Local footprints | Roads | Paths | Bridge lines | Tree and shrub instances |
| --- | ---: | ---: | ---: | ---: | ---: |
| Žvėrynas | 2,241 | 97.46 km | 79.77 km | 2.87 km | 33,745 |
| Northern Šnipiškės | 1,820 | 92.09 km | 74.31 km | 1.12 km | 25,634 |

Mapped lengths sum the built line fragments by class within each local build. They include local overlap and repeat sidewalks. They do not measure independently recognized streets or citywide inventory growth. The nine saved views loaded in Chromium with the game camera and no page or browser console errors. With buildings visible, the pitched low street rows distinguish the Žvėrynas historic grid and the Kernavės/Giedraičių area from wider flat-roofed blocks. With buildings hidden, the Žvėrynas grid, river crossings, divided Ozo approach and local streets toward it remain visible. Independent place recognition has not been measured. The largest standalone render tiles reached approximately 1.69 MB in Žvėrynas and 1.29 MB in northern Šnipiškės uncompressed. The Žvėrynas tile exceeds the 1.57 MB target.

## Local city review, 13 December 2026

The city now draws the Composers’ House and both embassies in Žvėrynas. The wooden frontages extend to S. Fino 4A, Utenos 17 and Širvintų 37. Their palette and shutter details are estimates based on the district. The restored western models include Sportima and its wings, the two Mada structures, Maxima, Pupa and Karoliniškės Market. See the district review and evidence.
