# Education in a city build

In Survey mode, open **Education** in Lazdynai (`west`) for a kindergarten and a school, or in Old Town (`old-town`) for university courtyards. The municipal game draws additional teaching buildings between the detailed districts.

## City discovery

Configure `education_file` in the municipal configuration and, for standalone districts, in the shared building-fabric configuration or directly in the area. The profile points to a derived inventory and supplies local exterior references, estimated heights, roof defaults and optional geographic exceptions. The renderer supports kindergarten, school, modern academic and historic academic families. Each new city's review should select a built exterior for each applicable family, inspect its roof and neighbouring block and record gaps.

```sh
./city education vilnius --offline
./city build west --offline
./city build old-town --offline
npm --prefix game run build
./city preview west
./city build vilnius --offline
./city export-tiles vilnius --out generated/vilnius-tiles
./city base vilnius --offline
./city preview vilnius
```

Discovery reads the external Geofabrik OSM extract and municipal district polygons. The inventory stores the original OSM keys, WGS84 positions, building rings, source URLs, dates, terms and input SHA-256 receipts. Districts and the base layer compile the exteriors for offline play. OSM is © OpenStreetMap contributors, ODbL 1.0. The municipal boundary service gives no explicit redistribution licence in the layer metadata. Exterior sources are visual references. In-game finishes and geometry are generated locally. [City profile](../configs/vilnius-education-profiles.json) · [Derived inventory](../configs/vilnius-education.json)

## Vilnius snapshot

The December 3, 2026 extract yields the following records within the municipal district union. An amenity record can represent a campus, a faculty, a whole institution or one of its premises. A building serving a campus may have a separate ID. Multiple records may refer to the same organisation.

| Mapped use | Amenity records | Selected building outlines | Amenity records without a matched outline |
| --- | ---: | ---: | ---: |
| Kindergarten | 195 | 166 | 34 |
| School | 172 | 174 | 22 |
| University or college | 53 | 99 | 11 |
| Total | 420 | 439 | 67 |

The higher education group includes 34 university and 19 college amenity records. A building tag describes a building's mapped type and may outlast its original occupant. Operating status, enrolment and capacity were outside this survey.

- **Observed.** The inventory retains amenity names, operators where present, location, building contours and mapped roof, finish, storey and height attributes. Existing detailed buildings keep their surveyed dimensions and custom architectural treatments.
- **Derived.** Of 439 footprints, 430 carry education tags themselves. For nine parcels with no explicitly tagged teaching block, the generator chooses the largest eligible building fully enclosed in that parcel, with a minimum estimated area of 150 m². The selection excludes residential, service and sports building types. A point mapped inside shared premises stays in the inventory. It cannot by itself change the host's whole facade. Detailed scenes use the OSM identity or a unique cadastral match with at least 75% intersection over union. Ambiguous matches remain unresolved.
- **Estimated and synthetic.** City profiles supply heights when measurements and storeys are missing. Each exterior keeps the actual mapped plan, including inner courts. Family roof forms fill gaps. Window spacing, entry shades, accent colours and roof materials are illustrative. Entrance positions have no routing meaning.

## Exterior families and camera review

| Family | Reference and model | What is visible from the game camera |
| --- | --- | --- |
| Kindergarten | Bajorėlis is a two-storey kindergarten. Broad low windows and coloured reveals indicate group rooms in the generic model. [Municipal opening report](https://vilnius.lt/naujienos/jaunu-seimu-pamegtose-bajoru-kalvose-sostineje-duris-atveria-naujas-darzelis-bajorelis) | At Spygliukas the perimeter steps back between low wings. Trees hide part of the near facade, while the ochre, orange and green window frames remain visible along two sides. Game view · [Mapped outline](https://www.openstreetmap.org/way/59996216) |
| School | Pilaitė Gymnasium groups classrooms around shared spaces. Repeated classroom bays and continuous sill bands distinguish the teaching blocks from apartments. [Architects' project](https://www.doarchitects.lt/pilaites-gimnazija) | At Teofilius Matulionis Gymnasium the flat classroom ranges enclose a rectangular court. The opening remains visible from above, and the long window bands read beside the apartment blocks. Game view · [Mapped outline](https://www.openstreetmap.org/relation/16023576) |
| Modern university | The Life Sciences Centre at Saulėtekis uses large volumes with vertical facade divisions. A taller glazed bay and pale piers carry that rhythm along the mapped wings. [Facade supplier](https://www.rieder.cc/project/vilnius-university) | At Saulėtekis the pale vertical piers group the glazing into tall bays. The open courts cut through the flat roof and the separate wings remain legible. Game view |
| Historic university | The Vilnius University ensemble forms a series of enclosed courts. Its configured area favours pitched roofs, tall masonry bays and cornices. [University courtyard guide](https://www.vu.lt/en/university/structure/Branches) | At Aula Rectoris the long red roof and pale ranges frame an open court. Individual vaults and decorative details are generalized. Game view · [Mapped outline](https://www.openstreetmap.org/way/531948369) |

The catalog and the Lazdynai scene reproduced byte for byte from the external cache. The two independent district builds covered both modern and historic fabrics. The five unresolved cadastral matches in the central pilot involve smaller OSM ranges grouped into larger footprints, or a single OSM outline spanning multiple cadastral parts. Their best overlaps were 1–43%. The base layer excludes all outlines intersecting a detailed district to avoid constructing a second building there.

The final city bundle contains 434 distinct education footprints. Detailed tiles own 78, including the individually modelled Antakalnis Gymnasium. The base layer owns 356. Three duplicate shells from overlapping cadastral and OSM districts remain in the tile properties for provenance and are drawn once. The normal city view also shows the long classroom bands at Pilaitė and the lower broken roofline at Bajorų. In these outlying areas the ground texture and 100 m elevation grid generalize the surrounding streets and grading. Pilaitė game view · Bajorų game view
