# Central Vilnius reconstruction · December 4, 2026

This report records the first reconstruction of the Neris corridor between Europa Tower and Cathedral Square. The browser rendered 1,080 selectable building footprints, along with roads, pedestrian links, the river, bridge structures and a terrain surface. The [landmark study](RECOGNITION.md) records the subsequent architectural models and anonymous game views.

## What the sources support

| Pilot measurement | Result |
| --- | ---: |
| Intersecting building footprints after checking the exact study window | 1,080 |
| Published landmark heights | 2 (0.2%) |
| Estimated heights from storeys or OSM height tags | 784 (72.6%) |
| Synthetic heights assigned from footprint size or class | 294 (27.2%) |
| Buildings with a floor count | 781 (72.3%) |
| Buildings with an identified roof shape | 234 (21.7%) |
| Roads / paths / bridge features / water features | 1,144 / 1,032 / 19 / 5 |
| LiDAR tiles / classified ground returns in the working window | 49 / 52,332,033 |
| Terrain grid / minimum and maximum elevations | 150 × 163 / 86.30–142.04 m |

Percentages use the 1,080 emitted footprints as the denominator. The 19 bridge features include centerlines and outlines. They do not establish a count of physical bridges. Completeness against an independent survey of every standing building and unaided landmark recognition have not been measured.

**Footprints and registry.** The cadastre returned 1,127 candidate polygons for the geographic envelope. Filtering in the local projected coordinate system left 1,080 intersecting footprints. The renderer retains the whole footprint at a boundary so building IDs and outlines remain useful on neighboring maps. The Centre of Registers archive for Vilnius contains point records, dated December 1, 2026. Within the pilot, 832 points yielded consistent positive storey counts for 733 footprints. Another 27 footprints had conflicting counts. The municipal topographic layer returned 67 candidates, including 58 with storeys and zero with a usable height or roof value. Sixteen municipal polygons could be matched uniquely under the overlap rule. [GRPK catalog](https://data.gov.lt/datasets/1302/?resource_version=1684) · [Centre of Registers](https://data.gov.lt/datasets/2838/) · [Municipal topographic layer](https://gis.vplanas.lt/arcgis/rest/services/Baziniai_zemelapiai/Vilnius_basemap_dark_calibrated/MapServer/22)

**Height and roof coverage.** The harness matched 328 OSM building records to GRPK polygons. Of these, 33 had a usable numerical height, 288 a floor count and 232 a roof tag. After resolving overlaps between sources, the scene uses 707 heights estimated from registered storeys, 46 from OSM storeys and 31 directly from OSM height tags of unverified measurement method. The storey-based rule assumes 3.2 m per storey. The two published landmark heights take precedence. The renderer can generate simple roof profiles where the recorded shape is supported. Ridge orientation and pitch are approximations. [OSM building data](https://www.openstreetmap.org/copyright)

**Terrain and water.** The municipal LAS headers are dated June 10, 2019. Ground-class returns were averaged in 2 m cells and gaps were interpolated before resampling to approximately 10 m spacing. 96.22% of display nodes are within 10 m of a populated ground cell. The largest estimated gap is 48.2 m. The municipal tile index supports the inferred EPSG:3346 horizontal reference. The LAS headers did not establish the vertical datum. There were no class 6 building returns in this selection. The viewer approximates the water surface and deck levels. Water depth, a dated water level and surveyed bridge clearance remain unknown. [Vilnius GIS](https://maps.vilnius.lt/en)

## Three landmark checks

| View | Verified input | Detail that would improve recognition |
| --- | --- | --- |
| Europa Tower | Matched footprint, 129 m published architectural height, 33 storeys. | The crown, setbacks and facade articulation need additional geometry. [CTBUH](https://www.skyscrapercenter.com/building/europa-tower/4604) |
| White Bridge | One OSM deck outline, a pedestrian centerline and three connected approach features. The two banks and their relationship to the bridge can be inspected. | The support structure, railings and deck profile need independent measurements. [Deck](https://www.openstreetmap.org/way/391282314) · [Centerline](https://www.openstreetmap.org/way/4870120) |
| Vilnius Cathedral | The nave has a matched footprint, an estimated 20 m height and a documented gabled main roof. The bell tower is a separate object with a documented dome and a published 57 m height including the cross. | The portico, columns, side chapels, bell tower stages and cross require a more detailed model. [Cathedral](https://www.katedra.lt/architektura) · [Bell tower](https://www.govilnius.lt/visit-vilnius/places/the-cathedral-basilica-of-st-stanislaus-and-st-ladislaus) |

## Reuse and available models

- The national GRPK polygons and the registry points are cataloged under CC BY 4.0. The game transforms the geometries and derives new attributes. OpenStreetMap features and matched attributes carry ODbL attribution. The viewer includes credits and individual source links. [GRPK terms](https://data.gov.lt/datasets/1302/?resource_version=1684) · [Registry terms](https://data.gov.lt/datasets/2838/) · [OSM attribution](https://osmfoundation.org/wiki/Attribution_Guidelines)
- The municipal GIS provides downloads of the LAS tiles. Dataset-specific redistribution terms remain unconfirmed. Keep the terrain-derived pilot in local research use pending verification. The separately licensed 2017 national survey is a candidate for a distributable replacement for the municipal tiles. [Municipal GIS](https://maps.vilnius.lt/en) · [2017 national survey license](https://data.gov.lt/datasets/2567/?resource_version=982)
- The municipal 3D service exposes I3S geometry and height fields. Its public catalog item has no reuse terms. Its citywide height statistics include negative values and cannot be used as evidence of pilot coverage. No municipal mesh was incorporated. [Service metadata](https://opencity.idvilnius.lt/server/rest/services/Hosted/Pastatai_3D/SceneServer) · [Portal item](https://opencity.idvilnius.lt/portal/sharing/rest/content/items/ac732db33daa4642bbbe85969280adc7?f=json)
- The heritage catalog lists the cathedral, bell tower and Gediminas Castle Tower, with 8, 3 and 6 associated image or iconography records respectively. Their entries have no linked 3D model or drawing file. Location queries found no entries for Europa Tower or White Bridge. [Heritage catalog entries](https://opencity.idvilnius.lt/atviras/rest/services/Kultura/KPSE/MapServer/0/query?objectIds=4083%2C4084%2C4098&outFields=OBJECTID%2CPAVADIN%2CKVR_NR%2CYRA_3D%2CYRA_DWG%2CYRA_PDF&returnGeometry=false&f=json)

## Reproduction

The pilot manifest records 58 source requests and 4,652,322,092 input bytes. A second configuration produced 14 building footprints, 62 geography features and a 31 × 40 terrain grid from four LiDAR tiles. The build, filtering, rendering and selection code is shared between the two areas.

The normal build and an offline build from the saved inputs produced byte-identical scenes and manifests for both areas. Four automated checks passed, including validation that landmark camera targets intersect their actual footprints or bridge deck. Chromium loaded all three pilot views and the neighboring area with zero external requests or page errors. Picking Europa Tower displayed its published 129 m height, and filtering estimated and synthetic heights reduced the pilot from 1,080 visible buildings to two.

The local bundles include exact input SHA-256 receipts. The tracked acquisition manifests for this run are pilot and neighbor. Use the commands in the project README to reproduce them or to refresh the snapshot in a new cache.
