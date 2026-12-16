# Central blocks and Kalnų Park

The v3 city detail scenes supplied individual ordinary buildings where a detailed area intersected the footprint. The street atlas and off-detail ground already covered the city centre, including some gaps between those areas. Three new detail scenes supply mapped footprints, surface types, pedestrian paths and nearby vegetation in those gaps. They retain the existing named buildings, architecture recipes and courtyard interiors where the source scenes overlap.

| Scene | WGS84 bounds (west, south, east, north) | Role | Camera IDs |
| --- | --- | --- | --- |
| `central-blocks` | 25.2745, 54.6725, 25.293, 54.6845 | Southern Old Town blocks and courtyards between Stotis, Town Hall and Užupis | `old-town-south-roofs` |
| `naujamiestis-blocks` | 25.255, 54.6725, 25.276, 54.6895 | Western background blocks and their frontages around Naujamiestis | `naujamiestis-roofs` |
| `kalnu-parkas` | 25.2875, 54.678, 25.3035, 54.6915 | Cathedral and university approaches, the Vilnelė valley and the forested Kalnų Park slopes | `pilies-quarter`, `kalnu-park-overlook`, `three-crosses`, `dainu-slenis` |

## Sources and interpretation

- OpenStreetMap supplies the footprint outlines, inner rings, observed roof tags, mapped streets and paths, level and surface attributes and some individual trees. Each scene keeps its API receipt and attribution under the [ODbL](https://www.openstreetmap.org/copyright). District fabric estimates the roof type, shape detail and height where neither mapped attributes nor classified roof returns provide them. Coverage stops at the documented scene extents.
- Municipal airborne lidar supplies the Kalnų Park terrain and eligible local building heights. The 35 classified tile source URLs and file hashes are recorded in the park receipt. The source operates in Lithuania TM (EPSG:3346), and the build resamples ground on a roughly 10 m geographic lattice in WGS84. Across the rectangle, 98.27% of terrain samples are within 10 m of a classified ground return. The highest and lowest grid samples are 164.8 m and 86.74 m. The municipal source's vertical datum remains unverified. The two western scenes use the existing Skadi elevation adapter. In the merged city, the original terrain grid retains priority in existing detailed areas, and the new sources taper at uncovered edges over 60 m. [Terrain source and limitations](LANDSCAPE.md)
- Municipal tree inventory and mowing surfaces use [the existing landscape adapters](LANDSCAPE.md). The park scene has 10,568 vegetation instances, including 1,978 synthetic woodland trees. Of those, 1,198 complete local survey gaps in the [mapped woodland below the crosses](https://www.openstreetmap.org/relation/8031041). Their trunks fall at least 9 m from individual tree records and 2.5 m from the resolved woodland edge. Mapped clearings, paths and hard surfaces are outside the planting mask. Surfaces and the woodland pattern represent the source snapshots at acquisition.
- The [reserve directorate's evacuation plans](https://vilniauspilys.lrv.lt/media/viesa/saugykla/2024/6/Uw8TGxG3sNA.pdf) show the relation between the river valley, Dainų slėnis, the flat Stalo Hill clearing and the routes between the summits. The local scene contains 93 mapped stair line fragments, including the radial wooden stairs at the open-air amphitheatre and the hillsides overlooking the Vilnelė. Stairs and paths keep mapped alignments and surface tags.
- Go Vilnius reports [a 12 m reinforced-concrete monument](https://www.govilnius.lt/visit-vilnius/places/the-hill-of-three-crosses). Three Crosses uses the mapped OSM position and the higher central cross, shorter side crosses and common base visible in the official photographs. Smaller dimensions, finish and rotation are estimates. Special event lighting is excluded.
- Ground and the curved amphitheatre stand follow the [mapped floor](https://www.openstreetmap.org/way/1059393283) and [6 m grandstand](https://www.openstreetmap.org/way/226358907). The [2021 reserve directorate survey](https://vilniauspilys.lrv.lt/lt/naujienos/artejant-dainu-sventems-apskaiciuota-kalnu-parko-estrados-tribunos-laikomoji-galia-LDW/) records timber decking on the steel choir structure. The game represents the roofless tiers and the open concrete performance floor. Tier spacing and finishes are estimated. Individual audience seats, stage rigging and temporary event furniture are excluded.

## Overlap and source ownership

The city keeps the existing feature on an identical ID. Prior release v1 buildings were also compared against the proposed OSM shells geometrically. For a different-ID collision, each existing host had to cover more than 2% of the incoming mapped shell and the intersecting areas together had to exceed 25%. The area configs record the actual stable host IDs. An incoming shell is suppressed during the city export only when all those hosts have already been loaded. The comparison identified 105 candidates in the southern Old Town, 140 around Naujamiestis and 66 around Kalnų Park. Four of the park guards repeat the existing riverfront suppressions for incoming OSM features whose matches were already suppressed in the earlier city export. Open spaces keep their mapped surfaces and the existing city hydrography takes precedence. The Kalnų Park area uses the same estimated Neris water plane as the neighbouring riverfront scene inside its bounds.

The scoped `continue_land_cover` option preserves earlier parcel footprints and materials. Later surveys fill gaps using their own resolved parcel boundaries and rings. If two surveys use the same parcel ID, the new geometry receives a continuation ID so both covered parts survive the merge. The tiled export recovers the complete mapped areas of the meadow by the Three Crosses viewpoint (OSM 20231793) and the woodland below it (OSM 8031041). Three representative points fell inside the expected material polygons after export.

## Offline build and local preview

```sh
./city build central-blocks --offline --tiles
./city build naujamiestis-blocks --offline --tiles
./city build kalnu-parkas --offline --tiles
npm --prefix game run build
./city preview kalnu-parkas-tiles
```

| Scene | Local footprints | Geographic features | Scene SHA-256 | Source receipt SHA-256 |
| --- | ---: | ---: | --- | --- |
| Southern Old Town | 1,292 | 3,665 | `5cf7a313f013dedd92d13f18567b6bc42d08d207bffda4acb3ee8b1074fd16b9` | `3d0eafbba1009d16eb13047e055fad779493ae2998e8d93251f8ab64e744302e` |
| Naujamiestis | 1,431 | 5,643 | `e02edfece9f531ae1f143516d7b9bdf40a42fefc76945a1665fa0d982ca936fb` | `57c7b5c72ec977513e50285a2a8381d21f21e49b182ddbb8b0e51ca5f726ea33` |
| Kalnų Park and the Vilnelė | 649 | 2,581 | `1b18194026c06658b08e29a1640df3706d849e72ce58eae05499a5d0566f00c2` | `1a221e33dd69dcfaeba8eabc78f7db737eab6c0465737dcbc6e50b4b60cfbe6e` |

These counts describe the standalone scenes. City export also applies feature ownership, the overlap rules and the citywide municipal street network. Street coverage

## Gameplay checks

The three standalone scenes and source receipts rebuilt byte for byte from the external cache. The tiled previews loaded in Chromium with each area below 1.35 MB for its largest uncompressed render tile. At noon with labels hidden, the southern Old Town camera shows repeated pitched ranges turning around open courts. The Naujamiestis camera shows pitched perimeter ranges across larger rectangular blocks, with lower flat-roofed wings and planted interiors. Roof details remain estimates where the mapped outlines and tags do not establish the profile.

The park overview shows the ridge and ravine trails above the Vilnelė and the white Three Crosses silhouette on the open hilltop. The close camera resolves the higher central cross. Dainų slėnis shows the open floor and radial paths, with part of the choir stand obscured by foreground trees from the saved northern viewpoint. The buildings-off pass shows the hillside routes still connect the valley floor to the upper park. Independent place recognition has not been measured. The geometry check placed all 1,951 synthetic trees in the reviewed woodland inside its resolved boundary and at least 9 m from individual tree records. Their nearest distances to the mapped performance floor and the Three Crosses point were 17.73 m and 29.90 m respectively.

## Local city review, 13 December 2026

The local city reuses the existing Kablys, St Anne and Bernardine models. The national culture centre keeps the garden recesses under a pitched roof. The Panorama station hotel uses repeated brick and window bays and a low entrance canopy. See the district review and evidence.
