# Vilnius public release data review

Reviewed 5 December 2026 for a downloadable browser simulation, including a possible commercial release. The evidence comes from the current `generated/vilnius-tiles/scene.json`, the pilot and atlas, and publisher records. The browser receives structured records, geometry and timetables. Converting these to tiles or leaving original downloads in a private cache still distributes the resulting data.

| Input in the game | Finding for a public build |
|---|---|
| GRPK building geometry and Registrų centras records | The catalogues specify CC BY 4.0. Commercial reuse and adaptation are allowed. Credit the designated providers, link the licence and sources, and describe clipping, matching and geometry changes. [GRPK](https://data.gov.lt/datasets/1302/?resource_version=1684) · [Building register](https://data.gov.lt/datasets/2838/?resource_version=1443) · [Addresses](https://data.gov.lt/datasets/1351/) · [Purpose codes](https://data.gov.lt/datasets/1897/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| OpenStreetMap roads, buildings and attributes | Commercial use is allowed. The viewer already links the contributor credit. For public use of a derivative database, license it under ODbL and offer the database or the qualifying alterations in machine-readable form, free online. Preserve licence notices with distributed data. Determine which matched records form part of the derivative database before preparing the download. Independent game code can retain its own licence. [OSM](https://www.openstreetmap.org/copyright) · [ODbL §§4.2–4.6](https://opendatacommons.org/licenses/odbl/1-0/) · [Game attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines#Computer_games_and_simulations) |
| Municipal LiDAR in the pilot and merged terrain | The city links to the download. Its dashboard and the tile index used by the adapter supply no licence text in their item records. The city's open-data FAQ grants CC BY 4.0 for portal datasets. Coverage of the specific LAS files remains unconfirmed. Keep geometry derived from these files in the scope of any replacement, including elevations or heights where sampled. The separate 2017 national county-centre survey has an explicit CC BY 4.0 licence. Verify local coverage and accuracy when rebuilding. [City map portal](https://maps.vilnius.lt/lt) · [Download dashboard](https://www.arcgis.com/sharing/rest/content/items/444f88e9ecf548f4bcf4162f1a374b60?f=pjson) · [Tile index metadata](https://www.arcgis.com/sharing/rest/content/items/96989ced85ef496a94e2f4f19546c866?f=pjson) · [National replacement](https://data.gov.lt/datasets/2567/?resource_version=982) |
| Municipal signals, tree inventory, mowing areas and stop inventory | The portal FAQ permits commercial use of its open datasets with attribution, licence link and change notice. The release needs a catalogue-to-layer match for each source. An explicitly published Open_Data stops service gives a concrete alternative for stop locations and codes. Check field and date coverage before switching. Other field inventories and externally owned features require their own provenance. [City open-data FAQ](https://open.vilnius.lt/faq) · [Published stop service](https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Viesojo_transporto_stoteles/MapServer) |
| Lighting and shelter furniture | The project uses three Vilniaus apšvietimas services for positions, supports and colour, and a separate JCDecaux catalogue for street furniture. Layer-specific onward distribution permission was not established for these records. An open stop-location source can preserve stops independently of shelter detail. [Lighting sources](STREET-LIGHTING.md) · [Stop and shelter sources](TRANSPORT-STOPS.md) |
| JUDU schedules, detector data and historic ferry service | The operator lists its timetable feed and traffic dashboards alongside its usage rules. Clauses 5–7 cover direct use or external links, embedding data in the product and responsibility for real-time updates. Clauses 8–12 require adequate explanations for changed, interpreted or supplemented data, advance notice by email or in writing for a forthcoming publication analysing JUDU open data, attribution and responsibility for one's interpretations. The city also specifies timetable updates for the exact feed URL. The rules do not explicitly settle a downloadable offline copy replaying a fixed service day. Clarify that use, or source the replay from the LTSA national dataset, which expressly permits modelling and publishes GTFS under CC BY 4.0. Coverage of the chosen service day and summer ferry in that alternative remains untested. Match any detector feed separately. [JUDU rules, pp. 1–2](https://judu.lt/wp-content/uploads/2022/03/Duomenu-naudojimo-salygos-lt.pdf) · [Operator data catalogue](https://judu.lt/atviri-duomenys/) · [City timetable instructions](https://github.com/vilnius/transportas) · [LTSA alternative](https://data.gov.lt/datasets/1929/?resource_version=914) |
| TomTom traffic profile | The scene includes all 168 values in `roadTraffic.speedReference.travelMinutes10KmWeekly` as well as derived or quoted speeds. The Traffic Index permits non-commercial publication with clear attribution to TomTom International BV. Commercial use requires a written agreement. For a build intended for commercial reuse, replace the table and dependent calibration with independent measurements or documented simulation parameters. [TomTom Traffic Index copyright](https://www.tomtom.com/traffic-index/press/) |
| Water, alternative terrain and imagery | An official CC BY 4.0 UETK resource covers lake and reservoir attributes. Verify the licence or replace the exact river and polygon extracts served by the BIIP WFS, and check VVKD navigation records separately. Mapzen Skadi has source-dependent credits. ORT10LT and Esri imagery informed selected reconstructions. The release review should distinguish individually cited facts, alignments derived from imagery and any image redistribution. [UETK licensed attributes](https://data.gov.lt/datasets/1049/resource/13336) · [Current water inputs](WATER.md) · [Mapzen terrain](https://registry.opendata.aws/terrain-tiles/) · [ORT10LT source](https://www.geoportal.lt/arcgis/rest/services/NZT/ORT10LT_2024_2026/MapServer/info/iteminfo) |

## Landmark models

Dataset permissions address the geographic records. Modern architecture and sculptures can have separate authors. Lithuanian copyright law, Article 28, provides a public-place exception with conditions and a limitation when a work is the main subject of a reproduction made for direct or indirect commercial advantage. It also addresses copies of sculptures. Check individually featured protected works in the monument viewer, close-ups and promotional art before relying on that exception. A self-authored mesh records who modelled the object and does not by itself establish the rights to the underlying work. [Lithuanian copyright law, Article 28](https://e-seimas.lrs.lt/rs/actualedition/TAIS.81676/PBASCryiHt/format/ISO_PDF/#page=20)

The findings identify usable sources and release decisions. No rights-holder correspondence, replacement-data build or release-package verification was performed.

## Municipal signal supports and arms (read 2026-12-11)

Layers `Atramos (t)` (0, points) and `Atramos (l)` (15, lines) of the municipal signal inventory service
[Sviesoforai_redagavimas](https://zemelapiai.vplanas.lt/arcgis/rest/services/Sviesoforai/Sviesoforai_redagavimas/MapServer),
the same service as the signal heads (layer 4). Service and layer metadata read on 2026-12-11 at 14:12 UTC: no
description, no copyright text and no licence in the service or either layer; capabilities Map, Query, Data;
spatial reference LKS-94 (EPSG:3346), queried in WGS84. Redistribution licence unspecified, as for the heads; the
portal FAQ finding in the table above applies only once a catalogue entry is matched to these layers. The build
requests only the position, class, status and identifier fields; the layers also hold editor names, which are not
requested. Use: [Signal supports](SIGNAL-SUPPORTS.md).

## National lidar point data (Lidar_DR_LT), not downloaded

Dataset: "Aktualiausi Lidar_DR_LT - skaitmeniniai erdviniai lazerinio skenavimo taškų duomenys (2019-2026 m.)",
National Land Service (Nacionalinė žemės tarnyba prie Aplinkos ministerijos), LAZ on LKS-94 sheets, ground in
class 2. [Metadata](https://www.geoportal.lt/metadata-catalog/catalog/search/resource/details.page?uuid=%7B3C0D5E47-49CA-4132-88C1-EC3D1E4610B4%7D)
records only "Use constraints: License" without naming one; the [data.gov.lt entry](https://data.gov.lt/datasets/3987/)
is a draft without a licence field.

- Licence, observed by Viktoryia on 2026-12-11 on the geoportal.lt order page for the data (behind a login, not
  reached by the harness session): "data is provided under the Creative Commons Attribution International (CC BY)
  license". Status: observed by the project owner; the licence version is not confirmed (the order page needs an
  account the harness session does not use). Legal context: state spatial datasets are provided free under the
  Creative Commons reuse model by the procedure of [Order 3D-323 of 2022-05-12](https://e-seimas.lrs.lt/portal/legalAct/lt/TAD/7bc17c62d22a11ecb1b39d276e924a5d).
- Attribution the project would show (scene and tiled-manifest `sources`, the game's sources panel):
  "© Nacionalinė žemės tarnyba prie Aplinkos ministerijos, Lidar_DR_LT (CC BY); ground grid derived".
- Only derived ground grids would ship; the LAZ originals stay in the external cache with receipts.
- The national 1 m DEM service DTM-LT-1m (HNIT-Baltic) is not usable: non-commercial use inside Esri ArcGIS only,
  no reproduction ([item](https://www.arcgis.com/home/item.html?id=fef66dec83c14b0295180ecafa662aa0)).
- The national download was pending at the time of this review.
