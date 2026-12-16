# Building information and lighting

Open **Europa Tower** in the central district. Click the glass tower to see *Europos bokštas*, Konstitucijos pr. 7, its office use, mapped premises and sources. Set **City time** to 18:30 and then 02:00 with the card open. Compare the tower with the apartments on Architektų Street in the western district. **Escape** clears the selection. The same inspector is available in the municipal atlas after **Open street in 3D**.

## What the city builder knows

The building pipeline writes two records on the stable footprint ID. The full scene carries both. In a version 3 scene only the small lighting record travels with the rendering geometry. The inspector fetches the owning tile's properties on selection. A subsequent click reuses those details while they are cached. The cache is bounded by the smaller of 32 MiB and one eighth of the tile memory budget. Distant geometry keeps the footprint light profile and source tile key. A click on a coarse model requests its detailed tile, then resolves the visible surface at the same camera position. The browser needs only the built files.

| Record | Contents |
| --- | --- |
| `properties.activity` | Mapped name, normalized use and condition, addresses, premises, business hours, source records and dates. The title falls back from an available name to an address, a use such as *Office building*, then *Building*. |
| `properties.buildingLight` | Interior profile, applicable hours, separately scoped ground-floor hours, and an optional facade style. Authored parts identify the surfaces receiving illumination. |
| `metrics.building_activity` | Number of buildings and addressed footprints, premises count, use distribution, source snapshot and competing footprint IDs for ambiguous joins. |

OSM building attributes either belong to the footprint itself or come from a unique GRPK overlap match with intersection over union of at least 0.65. The builder retains OSM object links, original names and edit dates. Addresses and premises mapped separately must fall entirely within exactly one footprint. This includes boundary points and excludes courtyard holes. Ambiguous records stay in the build report. Points outside every footprint remain unassigned. A separately mapped tenant contributes its name and hours to the card. A ground-floor schedule requires explicit level 0 and agreement among the mapped ground-floor records. [OpenStreetMap source and terms](https://www.openstreetmap.org/copyright)

For Vilnius, the source adapter joins the Register of Addresses point record to house number by `AOB_KODAS` and verifies the street key `GAT_KODAS`. The point export declares LKS-94 / EPSG:3346. Its supplied longitude and latitude fields are used with the WGS84 scene footprints. The reviewed register snapshot is dated 1 December 2026. A label supplied by the register is observed, while its assignment through footprint containment is derived. The card retains corroborating records behind each distinct displayed address. Original downloads and acquisition receipts live in the external source cache. The register catalog specifies CC BY 4.0. [Register catalog](https://data.gov.lt/datasets/1351/) · [Vilnius points](https://www.registrucentras.lt/aduomenys/?byla=adr_gra_13.json) · [Address numbers](https://www.registrucentras.lt/aduomenys/?byla=adr_stat_lr.csv) · [Street names](https://www.registrucentras.lt/aduomenys/?byla=adr_gatves.csv)

The building register supplies a separate point and registered purpose for each cadastral building record. The adapter projects these LKS-94 points into the WGS84 scene and resolves the official purpose codes using the register's English labels. The card preserves the code's description, unique cadastral number, snapshot date and source. An unknown mapped use acquires a profile only when all matched records have the same normalized use. Diverging registered purposes remain individually visible. Engineering infrastructure and land-use code ranges are outside this building join. The December snapshot supplies registered purposes for 762 central, 106 western and 17 St Anne's footprints. [Building register](https://data.gov.lt/datasets/2838/) · [Purpose classifier](https://data.gov.lt/datasets/1897/) · [Official code table](https://get.data.gov.lt/datasets/gov/rc/ntr/ntr_paskirtys/NtrPaskirtiesTipas/:format/json)

Use and condition have independent evidence. A residential footprint containing mapped commercial premises becomes mixed use. A building type supplies an estimated activity schedule. Explicit abandoned, disused, ruined and under-construction records suppress interior light. Missing evidence leaves the condition unknown. A municipality's legal designation for tax purposes also covers neglected property and would need its own field and record match. [Municipal classification procedure](https://e-tar.lt/rs/legalact/dee9d386fc4e11f09a18eb2f15b49eee/)

## What changes during the day

Window visibility follows solar elevation at the configured city location. Occupancy profiles use local civil time and weekday. Apartments have morning and evening peaks, weekday offices taper after work, hotels keep a late-night baseline, and an unclassified building uses a restrained fallback. Supported mapped hours override the relevant profile. The evaluator handles 24/7, individual or ranged weekdays, separate time intervals, overnight ranges and closed days. Other expressions remain visible verbatim and use the category profile. A business inside a building does not define the hours of the whole block.

The lit fraction, individual windows and intensity are simulated. District differences emerge from their buildings and premises. The scene contains no measured neighborhood brightness or live occupancy feed. Ordinary facade textures encode glazing in the alpha channel. Batched geometry supplies the footprint seed and a shared schedule index. The city clock updates the shared table, preserving window assignments between visits and avoiding a separate light or draw call per window. On authored buildings only designated surfaces glow. Other custom models retain their geometry and show the scope of modeled lighting in the inspector.

The Cathedral belfry has a documented cool exterior wash with warm upper openings. St Anne's has documented architectural illumination, with the brick colour and intensity estimated. Both switch with dusk, independently of street lamps. Roofs keep their existing materials. The city configuration holds these decisions and source links. [Belfry lighting designer](https://thinklight.lt/galerija/vilniaus-katedros-varpine/) · [Vilnius lighting operator](https://www.vilniausapsvietimas.lt/naujienos/sviesos-galia-architekturinis-skyrius-apsviecia-vilniu-ir-jo-istorija/) · [City configuration](../configs/vilnius-building-activity.json)

## Night look under review (`?night=2`)

`?night=2` replaces the curves above with the configured `window_profiles` table: estimated hourly lit shares per use for weekdays and weekends. Offices, public and industrial buildings light by floor. Residential towers of 60 m and more are scaled down. A facade entry may carry a `wash` (tint, strength, falloff), a `status` and a `source`. The viewer applies a wash as emission on the wall surfaces of an ordinary building or an authored landmark. Roofs keep their materials. The same parameter enables a cool night grade. A building of unknown use whose mapped neighbours within 100 m are mostly housing (at least three of known use, half or more residential) follows the residential table (derived, `noteHousing` in `building-light.js`). Lit buildings and structures come from the [night lighting inventory](NIGHT-LIGHTING.md), not from the facade entries here. The default look is unchanged until the review is approved. Report, pictures and inventory

## Coverage and visual review

| Built area | Footprints | With an address | Mapped premises records | Unknown use |
| --- | ---: | ---: | ---: | ---: |
| Central district | 1,079 | 753 | 593 | 264 |
| Western district | 146 | 114 | 59 | 30 |
| St Anne's block | 45 | 30 | 19 | 23 |

The centre contains 118 office and 116 mixed-use footprints. Four have an explicit abandoned tag. Ten buildings have hours scoped to the building and four have a ground-floor schedule. The cached municipal build includes 36 detailed areas. Its central and western detail files matched the independent normal builds byte for byte.

From the Cathedral camera, the bell tower's dome, stacked octagonal stages and dark openings read against the cathedral by day. At night the openings and lower stages brighten while the dome remains dark. The St Anne's camera retains the three front pinnacles and pitched roof against the trees. The western oblique view shows the repeated flat roofs and angled apartment wings, with a different set of windows visible between 18:30 and 02:00. Belfry by day · Belfry by night · St Anne's · Western evening · Western night

## Reproduction and performance

Run the following from the repository root. Add `--offline` to a district build to require its archived inputs. The pointer test also uses the municipal atlas and the Stotis rail geometry.

```sh
./city build pilot --tiles
./city build west --tiles
./city build st-anne --tiles
./city build stotis
./city build vilnius --offline
npm --prefix game run build
./city preview pilot --port 8894
```

With the preview running, use `node game/scripts/check-building-activity.mjs --url http://127.0.0.1:8894` for screenshots, card parity, pointer targets, retry and stale-response checks. The output is recorded in the browser report.

Chrome 158, Metal on Apple M4 Pro, 1428 × 1400 drawing buffer, uncapped. Times are p95 frame intervals in milliseconds. Concurrent traffic and rendering changes in the working tree affect the before/after comparison. These samples describe the complete viewer. Timing and memory measurements

| Central route segment | Before, default time | After, default time | After, 02:00 | Tiled, 02:00 |
| --- | ---: | ---: | ---: | ---: |
| Overview hold | 10.1 | 9.5 | 6.3 | 7.3 |
| Orbit | 15.2 | 7.4 | 6.7 | 7.5 |
| Dense block | 14.0 | 6.4 | 5.8 | 6.6 |
| Eye level | 8.9 | 4.7 | 4.4 | 4.7 |

At the default time the first frame was at 2.22 s before and 2.09 s after. End-of-run JS heap was 407 and 384 MB respectively. At 02:00 the full/tiled heaps were 340/557 MB. The tiled eye-level transition had a 3.02 s settling frame. This hitch remains open despite the steady-state frame times. The largest pilot render tile was 2.46 MB raw, 0.46 MB gzip. Its transfer size fits the exporter's 1.57 MB compressed target. The pilot has 10.70 MB of inspector properties across all 16 tiles. Selection loads the file for the clicked tile.

The browser check selected a distant building through a displayed parent tile, a moving car, scheduled bus, crossing pedestrian, staged vehicle and summer ferry. It also checked the station rails, the tile-loaded platform and lamp, and the municipal atlas entry. With Europa selected, the first tiled click completed in 62 ms and the second in 26 ms. Together they requested one properties file. Failed requests showed a working retry. Clearing the selection while a response was delayed kept the card closed.
