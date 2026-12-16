# Šeškinė Market and the Ukmergės approaches

`./city build seskine` and `./city preview seskine` open the market, the 5-, 9- and 12-storey estate, and two grade-separated crossings of Ukmergės Street. The detailed window uses WGS84 bounds `[25.2375, 54.7075, 25.262, 54.72]`. The municipal vegetation, land-cover, lighting and stop sources, OSM geometry and Skadi terrain are resolved at build time. The source receipt lists request URLs, retrieval dates and hashes. OSM is [ODbL](https://www.openstreetmap.org/copyright). The [atlas source inventory](STREET-ATLAS.md) records the source terms and publication caveats.

The market uses the mapped building wings and canopy extents. At the western entrance, an open pair of shallow roof ridges shelters yellow produce counters beside the lower enclosed flower market. Red-brick wings wrap the pedestrian crossing routes and keep the court open. The roof sections, parapets, glazing, counter spacing and heights are visual estimates. The 2022 municipal photographs and aerial imagery agree on the market's main access and roof layout. The imagery acquisition date is unavailable. Construction proposals in the consultation documents are excluded from the reconstruction. [Municipal photographs, printed pp. 22–23](https://vilnius.lt/rest/assets/5efa7f11-e203-4366-a88a-31a2f5d8c3d9#page=12) · [AUTC architectural profile](https://autc.lt/architekturos-objektas/?id=1981) · [Esri aerial reference](https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer)

The estate uses OSM footprints, floor counts and roof evidence, supplemented by the estate fabric for untagged roofs. Flat roofs trace the angular slab and tower profiles, leaving the planted courtyards between them. The 12-storey building south of the market uses the planning document's approximate 47 m height from Vilnius 3D. Individual panel and rooftop equipment placements are illustrative. [Municipal planning report](https://vilnius.lt/rest/assets/8c6ceea7-a2f9-4ea4-9e3c-eec02d58d75f?download=#page=12)

## Atlas joins

The western overlap contains the Ozo and Buivydiškių junction, with 75 shared road features and 139 shared paths against the Viršuliškės window. Existing Akropolis and northern Šnipiškės share Ozo carriageways to the east, with 64 and 47 shared road or path features respectively. The earlier viaduct and mall scenes keep their feature ownership, and the new scene extends clipped street lines outside their windows. The previous atlas produced zero new OSM/GRPK building pairs that reached both 82% of the smaller shell and 64% of the larger one. EPSG:3346 area intersections were used.

The area build has 442 buildings and 5,291 geography features. The baseline coverage check matched 46.239 of 46.239 road km and 67.364 of 67.365 path km. The area adds a rendered Alauša station and two education views using the shared profiles. The fountain catalogue has no reviewed model in these bounds. Four lighting positions conflict with above-ground footprints and remain suppressed by the shared checks.

## Gameplay review

Use the default oblique game view with labels hidden. The market court shows low canopies beside the brick volumes and the open internal passage. At the western entrance, the low roofs and yellow counters are visible from the street side. The estate view shows the alternating flat slab heights and planted spaces between irregular blocks. The building layer toggle removed all roof hits in each of the five standalone views. Recognition was reviewed internally.

The normal and cached offline builds produced identical scenes and source receipts. The architecture, fabric and scene-tile tests ran 33 checks with five existing skips.

The combined preview preserved the city backdrop and loaded the preserved crossings. The daytime transition from Akropolis reached the market and both crossings, with zero roof hits after toggling buildings off. The road-only views show the raised deck above the divided Ukmergės arterial, the clinic stops and the separate pedestrian paths, then the Ozo ramps and carriageways toward Viršuliškės. At 22:00, the transition from the Viršuliškės courts displays pavement light pools near the clinic stops and on the arterial approaches. The viaduct has no modeled deck-mounted lighting in this window. The low-memory profile showed the city base map in the distance during these comparisons. Clinic crossing with buildings off · Ozo approaches with buildings off · Pavement at 22:00

## Local city review, 13 December 2026

Stall counters and short beams distinguish the market aisles. The southern and two northern study windows are separate from the municipal build. See the district review and evidence.
