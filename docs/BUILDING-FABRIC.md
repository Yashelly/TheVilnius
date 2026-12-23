# Ordinary buildings in detailed scenes

The December 5, 2026 scene build assigns an architectural family to each footprint without an individually authored building or frontage. Three cameras show ordinary properties outside the reviewed ensembles.

| Preview | Camera under Street frontages | In-game example |
| --- | --- | --- |
| `./city preview old-town` | Vokiečių Street rooftops | Plastered courtyard ranges, tile and sheet roofs |
| `./city preview snipiskes` | Daugėliškio Street houses | Board siding, sash windows, shutters and gables |
| `./city preview west` | Architektų Street apartments | Panel seams, stacked balconies and flat roofs |

Run `npm --prefix game run build` and `./city build AREA` before opening the preview. Use `./city build AREA --offline` to reproduce a scene from its recorded inputs. Select a building to inspect its height, roof and source records. **Color by height evidence** switches the ordinary shells to the survey palette.

The [Kudirka Square review](references/kudirka-square.md) documents the underground-garage correction, memorial and individual roof layouts in the central block.

## Estimate panel apartment facades

`scripts/panel_series.py` is an optional study for residential estates in Vilnius. It uses the
[municipal panel housing survey](https://amiestas.lt/data/public/uploads/2025/06/pagrindinis_atnaujinkime-miesta-i-dalis-_-2024-11-22-_-patikslinta-po-viesinimo_.pdf#page=50)
for the design families and its district maps for Lazdynai, Žirmūnai and Baltupiai. See also the
[architecture guide for Viršuliškės and Karoliniškės](https://www.archfondas.lt/wp-content/uploads/2022/12/AEF_Vilniaus_miegamieji-rajonai.pdf#page=1),
the [Justiniškės district history](https://www.15min.lt/gyvenimas/naujiena/keliones/ekskursija-po-vilniu-sigito-gedos-rajonas-justiniskes-1630-702601)
and the [120V guide covering Pašilaičiai](https://visaginas.guide/serija-111-120v).

The [municipal guide, page 8](https://amiestas.lt/data/public/uploads/2025/06/pagrindinis_atnaujinkime-miesta-i-dalis-_-2024-11-22-_-patikslinta-po-viesinimo_.pdf#page=8)
describes the five-storey 1-464A rows. The [housing study, page 15](https://lsta.lt/files/events/2016-04-13%20LRS%20Energetikos%20kom/5%20R%20Savicko%20studija%20del%20vidaus%20sistemu.pdf#page=15)
places the start of construction in Šeškinė in 1978. These references describe estates and typical
plans. The dimensions and date windows below are working estimates for matching local footprints.

| Estimate | Candidate years | Required cues |
|---|---|---|
| Early slab | 1959–64 or 1967–68 | Five floors and a narrow rectangular plan, including early Naugarduko rows and later short rows about 36 m long. The exact series is unknown |
| Offset row | 1965–67 or 1968–71 | Nine floors in two short offset sections, or five floors with one longer section. The loggias are an estimate without a series number |
| 1-464A | 1963–68 | Five floors and a straight row roughly 12 m deep with four, six or eight sections |
| 1-464LI | 1968–81 | Five or nine floors with repeating sections, including staggered and angled five-storey wings |
| 120V | 1978–91 | Five or nine floors with repeated setbacks and short wall spans |
| Stepped wings | 1978–91 | A wide, partly empty bounding rectangle with repeated short returns on the wings. No series number inferred |
| Later stepped row | 1992–2000 | Five or nine floors, short spans, repeated returns and an average occupied depth of 12.5–15.5 m. No series number inferred |
| Tower | 1969–78 or 1982–91 | Compact twelve-storey rectangle or compact ten-storey stepped plan respectively |
| Renovated | 1955–91 | Plausible apartment footprint with five, nine, ten or twelve floors and a positive register flag or a matched completion record |

The [building register](https://data.gov.lt/datasets/2838/) must supply an observed panel wall, year
and storey count consistent with the scene, with one registered multi-apartment purpose. Untyped
cadastre outlines and generic building tags require a unique register match. An apartment block with a
shop qualifies only if the activity layer attributes the mixed use to mapped premises in that block. The study
skips reviewed buildings, special roof plans, conflicting facts and ambiguous outlines. A mapped concrete
wall is compatible with a panel plan. The helper leaves other explicit material or colour selections alone.

The [architecture guide](https://www.archfondas.lt/wp-content/uploads/2022/12/AEF_Vilniaus_miegamieji-rajonai.pdf#page=1)
dates the first Naugarduko panel rows to 1959. The helper measures the WGS84 polygon in LKS-94
(EPSG:3346) and ignores minor bends when counting corners. For staggered or angled wings, the depth
of the bounding rectangle includes parts of the yard. Dividing the footprint area by the long side
estimates how deep the occupied part is. Long stepped rows also need many short wall segments.

The score is a review checklist. It has no statistical interpretation. A match needs at least eight points.

- A matching plan earns five points. A slightly wider or narrower 1-464LI row earns four.
- The year earns three points, reduced to two for transitional dates outside 1969–78 for 1-464LI, outside 1982–90 for stepped forms, and for later rows.
- A supported floor count earns one point. A study window adds one more if every address identifies the
  same supported street. House numbers may differ. Missing or malformed labels, different streets and
  other street suffixes withhold the point. Buildings can still qualify with `Vilnius` as the fallback.

### Generate a whole district or city

The combined pass needs the paired engine with the five panel palettes, storey defaults and
panel viewer. The current public engine pin predates these features. Keep the default build
on that pin. To try the generator independently, point `PYTHONPATH` at the paired checkout
and supply a full district scene with survey facts, before exporting tiles.

```sh
PYTHONPATH=../Tyaicoon python3 scripts/panel_city.py generated/AREA/scene.json
PYTHONPATH=../Tyaicoon python3 scripts/panel_city.py generated/AREA/scene.json --output generated/AREA/panels.json
```

The first command reports counts. The second runs the same code and writes a new file.
On a compatible linked installation, use `./city build AREA --panel-details --tiles`
or `./city build vilnius --panel-details --tiles`. In an atlas the pass runs after ownership
and seam resolution, including on warm rebuilds. The receipt includes the counts. Rebuild
the distant model with `./city massing vilnius --atlas generated/vilnius`. The stage cache
tracks the manifest, including changes to the hashes of individual districts.

The pass checks storeys, assigns a compatible facade, then applies the reviewed colour,
equipment and cap tables. On remaining eligible flat roofs it estimates low rectangular
units from the section spacing and roof boundary. Every rounded footprint must clear the
perimeter and courtyards by 1 m and its neighbours by 0.9 m. A changed outline in the
review table needs another review. The generator never fills those gaps with guessed units
or copies round covers to new addresses. The renderer rechecks the layout against the
actual polygon and keeps the units in the existing roof batch.

Look in the inspection layer for `fabric.roof_fixture_method` and `fabric.synthetic_colours`.
Muted entrance surrounds share a street palette. Unreviewed roofs with generated units
use a stable grey tone. Neither choice is an observed paint colour. The five-storey
stepped layout separates recessed entrances from rear loggias only where a single face
has the characteristic pair of recesses. Check both sides when reviewing an address.

### Apartment entrances

The municipal atlas reads the inventory OSM extract once for the candidate building
ways when you run `./city build vilnius --panel-details --tiles`. It places doors on
the final outlines after district ownership and seam resolution. For a single district
or an untiled scene, supply a local extract from the same survey period.

```sh
./city build AREA --panel-details --entrance-osm lithuania.osm.pbf --tiles
PYTHONPATH=../Tyaicoon python3 scripts/panel_city.py generated/AREA/scene.json --entrance-osm lithuania.osm.pbf
```

Use the second command on an ordinary scene before panel details have been applied.
Without an extract the district and standalone commands retain the automatic layout.
Use a paired engine that supports `fabric.panel_entrances` for the five panel
series and `fabric.apartment_entrances` for other apartments. Render tiles carry
door positions and optional walk geometry. Inspect `entrance_reference` and `entrance_basis` for the
building way and the evidence behind each door. The source is
[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL.

- Use ground-level entrance nodes belonging to the actual building way. Staircase
  tags and apartment ranges give stronger evidence of residential use than a general
  entrance tag. No apartment numbers are copied. Service doors, shop nodes, shared
  building nodes and passages through buildings are excluded.
- Check the direction of a connected outside path at a corner. A small shift along
  the wall to clear a return counts as an estimate. A single unlabelled footpath
  cannot replace an automatic layout.
- Ordinary brick, plaster, rendered and panel blocks of 3–12 floors must have
  a registered multi-apartment use, or an OSM apartments tag where the register
  has no purpose. Place two or more mapped staircases or entrances with apartment
  ranges even without lawn coverage. Try the full row first. Each stair must
  fit the wall and clear neighbouring buildings. A public walk ending at a wall
  can identify another entrance if it approaches from outside and completes a
  regular row on that same wall. Unmarked endpoints remain estimates.
- When every marker is a residential stair or an entrance with apartment ranges
  and every marker has its own exterior footpath or steps, a wall shorter than
  2.3 m or less than 1.15 m of end clearance can rule out just that porch.
  Keep at least two remaining mapped centres at their original positions.
  Reject this partial layout if any path points the wrong way, a wall fit is
  ambiguous, markers are too close or landings overlap or hit a building.
  This exception never applies to estimated doors.
- Where mapped entrances and the existing layouts leave a block unresolved, check
  for repeated approaches in the [municipal mowing inventory](https://gis.vplanas.lt/arcgis/rest/services/Interaktyvus_zemelapis2/Miesto_tvarkymas_VMSA/MapServer/37).
  A short walk to a stair often shows up as a break between two lawns. Compare
  both long sides at 2 m from the outline and check that each gap persists on
  a nearby parallel line. Require a regular row, plausible end sections and
  a public footpath or driveway serving most of the row. A single break on
  the back can coexist with three or more walks on the front. Two competing
  rows, a conflicting walking endpoint or an obstructed landing veto the estimate.
- Skip custom models, missing or incomplete OSM ways and existing door layouts.
  The report counts rows inferred from lawns in `approach_buildings`. The
  `ordinary_entrance_buildings` count covers all ordinary buildings with new
  layouts, including those with mapped entrances. The two counts can overlap.
  Neither the mowing inventory nor a parallel road records a door.
- For mapped doors and doors inferred from lawn gaps, try a straight walk to
  the near edge of a public footpath or driveway 2.4–12 m away. The full width
  must meet the pavement. Reject crossings, obstructions and strips that cut
  through mapped lawns. Require another clear approach on the same side.
  `fabric.entrance_walks` stores visual estimates. The viewer can skip a walk
  where it does not fit. These estimates add no routes. Inspect
  `entrance_walk_sources` and `entrance_walk_basis` for the target IDs and method.
- At Vydūno g. 19 and 21, marked stairs face the shallow projections opposite deeper
  bays. Estimate missing centres on this repeated nine-storey plan only where both
  profiles recur at a 21–23.5 m pitch. Conflicting mapped stairs veto this inference.
  A rooftop enclosure alone cannot establish the entrance side.
- For blocks without mapped doors, compare the two faces of every stair section.
  Require at least three aligned pairs, with consistent spacing and end widths.
  The earlier five-storey plan (1978–1990) usually opens onto the recessed side.
  A competing driveway blocks that estimate unless a closer driveway serves the
  whole recessed side. The later variant (1992–1996) needs a parallel footpath
  along the projecting side. A mixed nine-storey plan (1992–1999) also needs that
  path and a row of three sections with different end profiles. With one deep
  projection the estimated door sits on its side, as mapped at Tolminkiemio g. 9.
  With two, the doors face forward near the corners, following the direction of
  the two mapped approaches at Tolminkiemio g. 17. These examples do not establish
  the actual orientation at other addresses. Mapped entrances take priority.
- Only count paths or drives running beside a majority of the sections, 1–16 m
  away. Discard lines touching or crossing the footprint, closed ways, tagged
  crossings, restricted access, bridges and tunnels. These checks use the
  district's available geography. Missing or incomplete tags can affect a guess.
  All such positions are estimates, including those supported by a path.
- The entire supplied layout replaces the automatic one. Mapping may be incomplete,
  particularly when a long block has just one marked door. Compare both sides and
  check the paths and stair windows before treating the count as complete. Keep
  manually supplied layouts and custom architectural models intact.

The build receipt separates `mapped_entrances` from `estimated_entrances`. The latter
includes adjusted corner positions. The application does no OSM lookup at runtime.

### Optional ORT10LT roof survey

Start with a street atlas or a single district built **without** panel details. The
atlas reader verifies each district checksum and uses the footprints after ownership
resolution. The survey selects the same five panel families as the generator. It
does not classify pitched roofs, custom architecture or other building types.
Run the commands from the city repository with the paired engine on `PYTHONPATH`.

```sh
python -m scripts.roof_survey generated/vilnius/scene.json --cache generated/ortho
python -m scripts.roof_survey generated/vilnius/scene.json --cache generated/ortho --fetch-limit 10 --output generated/roofs-01.json
python -m scripts.roof_survey generated/vilnius/scene.json --cache generated/ortho --output generated/roofs-offline.json
./city build vilnius --panel-details --roof-survey generated/roofs-offline.json --tiles
./city massing vilnius --atlas generated/vilnius
```

The first command reports the number of roofs, squares and uncached pixels. The
second downloads at most ten new squares sequentially. Run it again with a fresh
output name to continue. Keep the same input scene and reference order. The third
command uses only cached PNGs and their matching JSON receipts. An optional repeated
`--reference path/to/export.json` reuses earlier georeferenced squares before planning
new ones. Missing imagery is recorded separately from rejected measurements. A corrupt
or partial cached pair stops the run. Only the explicit fetch step contacts the source.
Keep imagery, receipts and survey outputs outside version control.

Each export covers a cluster of complete buildings at 20 cm per pixel. The survey
aligns the footprint to roof edges, samples neutral pixels away from the parapet and
looks for repeated bright components with adjacent shadows. A second pass can recover
weak lids in repeated sections with consistent shadow offsets. These are estimated
footprints. Their exact height and purpose cannot be inferred from this imagery.
The outline digest, floor count, construction year, building height and scene projection
must match at build time. Manual reviews and explicit roof finishes take priority.
The generator checks each rectangle against courtyards, the perimeter (0.4 m) and
other rectangles (0.75 m). When only the colour is usable, the equipment keeps its
synthetic layout and its own provenance. Weak matches keep the existing fallback.
The concrete finish recorded as observed by the Lithuanian register is understood by
the panel classifier even when the base vocabulary flags it as unread. The original
record stays intact.

Inspect `fabric.roof_colour_reference` and `fabric.roof_fixture_reference` for the
imagery credit and source digest. Only colour and geometry enter rendering tiles.
Source imagery is [ORT10LT © NŽT, © VšĮ SSVA](https://data.gov.lt/datasets/2564/?resource_version=1276),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The survey
derives colours and approximate rectangles from those images.

#### Shadow checks and rooftop enclosures

The same offline survey can recover additional small units where the lid blends
into the roof or adjacent highlights merge. It estimates the direction and length
of shadows from other units on that roof. Extra candidates require repeated spacing
or a cluster of matching shadow shapes, a consistent displacement and at least 2 m
of clearance from the roof boundary. The original measurements remain in order.
The centre of each lid is sampled independently. The renderer uses muted grey for
the indices in `fabric.roof_muted_lids` when their samples are similar to the roof.
Snow still uses the shared roof material.

The housing pass looks for a narrow projection with parallel bright rims that
continue onto the main roof, a crosspiece at the inner end and a sustained shadow
beside it. A parapet or a matching building outline alone is insufficient. The
image cannot confirm whether the enclosure serves a staircase, a lift or equipment.
The model reserves 2.3 m within the building height. The roof deck stays at the
same level across detail settings. This height is an estimate.

The survey stores each footprint as `[east, north, width, depth, angle]` in metres
and degrees, relative to the centre of the building's bounding box. The generator
validates `fabric.roof_housings` against the final outline and small units. If only
the large enclosures are measurable, it leaves their footprints clear when estimating
small units. A conflict with measured units suppresses the housing group. The
inspection layer retains `fabric.roof_housing_reference`. Old surveys omit the
optional fields and keep their original appearance. Use the paired Tyaicoon engine
with support for these fields when generating and viewing new tiles.

### Finish and colour evidence

- With a recorded plaster finish and a matching plan, keep the windows and balconies and cover the
  concrete joints. Plaster alone does not establish a renovation.
- A positive register flag or a matching entry in the [completed projects list](https://amiestas.lt/igyvendinti-projektai/renovuoti-daugiabuciai/105)
  or the [APVA project map](https://renomap.apva.lt/Vilniaus-miesto-57/)
  takes precedence over the historical layout. The extra entries in `configs/vilnius-panel-renovations.json`
  require both the building ID and a unique matching address. They fill gaps only after the same
  register checks. A recorded plaster finish is compatible with a verified completion and stays in
  `fabric.facts`. The project date and source stay in `fabric.renovation_project`.
- At Naugarduko g. 55 the design sheet AE-2023-235965-TDP-SA.B-6 specifies a light grey tile near
  RAL 7035. Its screen colour is an approximation. The completion record does not verify installed colours.
- Unrecorded colours are estimates. The helper replaces a previous renovation preset only when its
  rule, variant and ID-based colour agree. It preserves other existing paint. Plastered and renovated
  sections use muted fallback tones shared by street in the study areas and by finish elsewhere.
  Balcony details and glazing remain estimates. Towers and renovated blocks have no inferred series number.

### Reviewing street photographs

`configs/vilnius-panel-colours.json` holds a small, manually reviewed set of colour estimates.
Every entry needs the same footprint ID, unique address, construction year, floor count, facade
family and registered renovation year (including a missing year). An existing paint choice takes
precedence. A separate completion record also takes precedence over a pre-renovation photograph.
If the engine is unavailable during a dry run, the helper keeps any old preset it cannot verify.

Check the source link and compare the building outline, storeys, street signs and neighbouring
buildings. A camera heading can follow the photographer's route. For APVA projects, check that
the project point falls inside the footprint. The cited investment plan pictures show the building
**before** work. The project date is not a capture date. Use ordinary daylight images when comparing
the [city's examples of completed work](https://vilnius.lt/savivaldybe/daugiabuciu-valdymas/pastatu-renovacijos-nauda).

Sample several clear wall patches between windows. Compare their median colours across views
where possible. Avoid cast shadows, reflected sky, tree cover and coloured balcony fronts. Pick a
nearby shared tone to account for lighting and limit texture layers. Use `gable_color` on its own
when only the blank ends have a distinctive paint. The engine repeats this estimate on both ends
at close and medium range. The distant shell keeps the main wall colour. The inspection layer
stores the source in `fabric.colour_reference`. The build reads no remote imagery.

Record `balcony_color` only when a repeated opaque front has a recognisable colour, as at
Viršuliškių g. 17. A single bright side panel or a row with many different finishes is insufficient.
`entrance_color` estimates the surround behind the door, such as the ochre recess at P. Vileišio g. 27.
Each estimate repeats across the building. A photo of one entrance cannot establish the others.
The positions of open and glazed balconies are procedural. The register facts stay unchanged.

The [Panoramax](https://docs.panoramax.fr/federated-catalog/#pictures-and-metadata-licenses)
photographs by VietovesLt (2016) and Jurkis (2025) are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The colour estimates derived
from those pictures are provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Keep the photographer, date and source link with the estimates. The older views may predate
repainting. No source photographs are included in the repository.

Run the study on the full building records of an **untiled** scene before generating the render and
inspection layers. Replace `AREA` with a built district. The first command only prints one JSON record
per match with its ID, score and reasons. The second writes a separate scene and refuses to overwrite a file.

```sh
python scripts/panel_series.py generated/AREA/scene.json
python scripts/panel_series.py generated/AREA/scene.json --output generated/AREA/panel-preview.json
```

The optional output requires the paired Tyaicoon engine on `PYTHONPATH` because the current city pin
lacks the five palettes. The regular city build stays unchanged. The command skips targets already in
`scene.architecture` and by default changes only the fabric decision, keeping the survey facts. Render-only properties
lack the full evidence and yield no matches. Rebuild the render and inspection layers from the same scene.

### Recover missing storeys from the building register

Some apartment buildings have an observed floor count in `fabric.facts` but only a footprint-based
height in the scene. To review these buildings alongside the usual matches, run the following command
with the paired engine on `PYTHONPATH`.

```sh
python scripts/panel_series.py generated/AREA/scene.json --register-storeys
```

Rows with `register_floors` show the original height, the new estimate and the source. Add
`--output generated/AREA/storeys-preview.json` to write the proposal. This option only fills a missing
count when the height and method match the engine's default synthetic guess, the register identifies
one apartment building, and the usual facade checks pass. It skips custom storey heights, conflicting
records, existing floor counts and surveyed heights. The floor count is observed. The height is an
estimate at 3.2 metres per storey. Rebuild detail, inspection and distant models together to keep
the silhouette consistent across zoom levels.

The storeys come from [Registrų centras, building register](https://data.gov.lt/datasets/2838/?resource_version=1443)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The study uses facts already matched
to the scene's footprints. It preserves those facts and calculates heights locally.

### Review the flat roof colours

The optional [roof table](../configs/vilnius-panel-roofs.json) covers 51 panel buildings near
Taikos, Gedvydžių and Vaduvos streets. It contains derived colours only. The three
[ORT10LT exports](https://www.geoportal.lt/mapproxy/rest/services/nzt_ort10lt_2024_2026/MapServer)
come from layer 6. The [capture index](https://www.geoportal.lt/mapproxy/rest/services/nzt_ort10lt_2024_2026/MapServer/2)
dates these areas to 15 June 2025. ORT10LT © Nacionalinė žemės tarnyba prie Aplinkos ministerijos
and © VšĮ SSVA. [Dataset](https://data.gov.lt/datasets/2564/?resource_version=1276) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Run this on the full panel preview after choosing building owners, before generating distant models
and tiles. Omit `--output` to list matching buildings. The paired engine must understand
`fabric.roof_color`. The current city pin does not display the new field.

```sh
python scripts/panel_roofs.py generated/AREA/storeys-preview.json --output generated/AREA/roofs-preview.json
```

The overlay checks the ID, address, outline digest, construction year, storey count, facade family
and renovation year. It skips competing finishes, plans, review flags and bespoke models. It changes
neither the roof type nor the height. A new footprint or later renovation needs another review.

For each 2,688-pixel square export, the table records the request, retrieval date and SHA-256.
Confirm the extent with the same request using `f=json`. Project each outline to EPSG:3857 and
convert it to image pixels from the top left. Tall roofs can appear several metres away from
their footprint. The reviewed displacement in `offset_px` is rightward and downward in the image.
Only the sampling mask moves. Always check the outline against neighbouring roofs before accepting it.

The study aligned footprint boundaries to image gradients at about 20 cm per pixel, then sampled
9 pixels inside each roof. It excluded dark shade, bright caps, saturated patches and green foliage.
At least 70% of the interior had to fall within 21 levels per channel of the filtered median.
The table gives the final median in sRGB. To reduce the common blue cast of these grey roofs,
subtract the area's `bias_rgb` from it. This correction uses 75% of the median channel differences
from each building's mean grey. These are colour estimates under one set of lighting conditions.
Do not use the correction for coloured tiles or infer heights and roof pitches from a single view.

### Preview equipment on the same flat roofs

Add `--fixtures` to the colour command to use the [reviewed layouts](../configs/vilnius-panel-roof-fixtures.json).
It also works on an existing colour preview from the same review. The paired engine must support
`fabric.roof_fixtures`. The usual command without this option still applies colours alone.

```sh
python scripts/panel_roofs.py generated/AREA/roofs-preview.json --fixtures --output generated/AREA/fixtures-preview.json
```

The table contains 578 estimated footprints across 44 roofs. They replace the single generic
equipment block in detailed views. Existing equipment and roof plans take precedence. Review
the layout again if an export checksum, roof alignment, building outline or address changes.

The source and licence are the same ORT10LT exports credited above. We marked repeated bright
rectangles beside shadows at least four pixels inside each aligned roof. We checked them against
the source image, discarding edge strips and ambiguous reflections. We left seven roofs out
because of weak contrast, merged highlights, glare or overlapping estimates. Missing marks do
not imply an empty roof. A single aerial view cannot identify the equipment or measure its height.

Each row gives the east and north offsets in metres from the outer footprint bounding box centre,
then width and depth in metres and the angle of the width axis in degrees counterclockwise from east.
Subtract the centre of the aligned outline from the image coordinates, reverse the vertical offset
and multiply both offsets by 0.2 metres per pixel. The decimal places preserve the estimated layout.
The images do not establish centimetre accuracy.

On close pairs, the bright edges can blend at a normal camera angle. For this preview we
kept the centres and orientations fixed and trimmed both estimates equally in 5 cm steps
until the nearest edges were at least 0.75 m apart. We kept each width at least 0.8 m
and each depth at least 0.5 m, with the largest required trim winning for shared neighbours.
The gap is a display choice. Keep this adjustment local to these estimates.

### Round covers on Vaduvos Street

The same `--fixtures` pass includes seven small round covers near the parapet of four buildings.
Each `caps` row gives the east and north offsets in the same frame as the rectangles, then the
estimated diameter in metres. Only the exact reviewed layout can receive these additions.
The photo link stays in the inspection record. The roof tiles contain the three numbers per cover.

The street photos below are by VietovesLt on Panoramax, 26 September 2016,
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The ORT10LT licence above
applies to the aerial source. The photo references have their own attribution.

| Estimated placement | Street view | Visible cue |
| --- | --- | --- |
| Vaduvos g. 16 | [West side](https://panoramax.openstreetmap.fr/#pic=f979b054-adf8-4b3c-90c5-1d288792e81f) | Round overhang, dark underside and narrower shaft |
| Vaduvos g. 18 | [South corner](https://panoramax.openstreetmap.fr/#pic=651f3974-b875-43e8-85aa-a6d675083b35) | Two covers above the recessed facade |
| Vaduvos g. 24 | [South end](https://panoramax.openstreetmap.fr/#pic=3c3b23ac-0402-4208-b39d-33a815558a7a) | One cover above the entrance side |
| Vaduvos g. 25 | [West side](https://panoramax.openstreetmap.fr/#pic=93db47d3-755f-47a1-a1e0-7ebd8519bda0) | Repeated brown covers over the stair bays |

We estimated the building associations from the camera locations, directions, visible end walls
and stair spacing. A single photo can include adjacent buildings. The centres follow the corresponding
recesses in the mapped outline. The 0.75 m diameter, height and colour are illustrative. The photos
predate the 2025 aerial survey and do not establish the present condition, material or function.
The rectangular units retain their separate footprints. No grille pattern was visible.

## Apartment buildings with a hall facade

The retail tag at Pilies g. 32 and the size of two buildings near the station led to industrial windows on
residential streets. The [area profiles](../configs/vilnius-building-fabric.json) record the street photographs
and the surface chosen for each building. Pilies g. 32 and V. Šopeno g. 1 use plaster. V. Šopeno g. 12 uses
exposed brick. A masonry record alone cannot distinguish the two finishes.

The activity stage checks each `residential_facades` entry against the current footprint and the existing
Registrų centras import. It needs one unambiguous multi-apartment record (140), the reviewed identifiers,
the same footprint area in square metres and matching storey counts. It only revisits the historic retail
and generic station `hall` defaults. Explicit wall materials, custom architecture, education and areas with
business sign layouts take precedence. Check Geležinkelio g. 8 as a control. Its warehouse should keep
the hall treatment.

The review travels in the building details. The renderer reads the existing family field. Roof shape, height,
premises and lighting inputs stay in place, though the family can change generated eaves, chimneys and
rooftop equipment. These families approximate the street view. They do not model individual shop windows
or decorative masonry.

## Recent apartment buildings

The [finish list](../configs/vilnius-modern-finishes.json) gives six reviewed projects an illustrative palette.
Each entry requires an exact footprint ID, register number and address. The linked project references informed the
colours and window shapes. They do not establish the layout of every elevation. Retain the original building facts,
including mapped finishes and entrance rows. A renovation or a conflicting observation blocks the change.

The city can give recent apartment buildings taller windows and contrasting balcony bays. The two registers
provide evidence for age, use and floor count. The glazing, projecting balconies and colours are synthetic.
The feature stays off when the linked engine lacks the `contemporary` palette. Update the linked engine
and viewer together before building scenes with this family.

The index in `configs/vilnius-modern-residential.json` credits both extracts under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It joins [DataLab residential buildings](https://data.gov.lt/datasets/3916/)
to [Registrų centras building points](https://data.gov.lt/datasets/2838/) by unique object number. It records
the public extract dates, SHA-256 values and endpoints. Download those two extracts locally, preserving
the Vilnius municipality filter on the CSV. To check the index, run

```sh
python3 scripts/modern_residential.py --residential /path/to/gyvenamieji.csv --points /path/to/points.zip --check
```

Omit `--check` to regenerate the index. Review changes in the source dates and the matched records.
The index requires a completed building from 2010 onward with at least four storeys, matching object type
and floor counts, apartment use 140 and no recorded reconstruction. The build rechecks the point and storeys
against the current registry cache. Each eligible flat-roof panel or generic recent-apartment footprint must contain just one registry point
at least two metres from its boundary, cover at least 80 m² and have 2.4 to 4.5 metres of height per storey.
Authored designs, fitted signs and conflicting activity take precedence.

Standalone builds run this check after assigning uses. The Vilnius atlas waits for duplicate removal and
restoration across district boundaries. Shared register records keep their previous treatment. Inspect
`fabric.modernReview` in the building details for the record, completion year and source. The render tile carries the family and optional paint. Compare the three blocks on Šatrijos from
`?intro=0&cam=25.272316,54.702884,188,317,49&time=14:30&speed=0&season=summer`.

## Roof recognition review

Apply this check when adding or revising a landmark, a frontage or a district building family.

1. Compare the block with a dated aerial image or mapped roof outlines. Use an oblique photograph for features whose height or profile matters. Trace the above-ground wings, open courts, ridge directions and changes in roof level. Check the mapped use of any apparent roof spanning a public square.
2. Choose the cues visible at playing scale. For a distinctive building these might be a glazed vault, a stepped service wing or a particular arrangement of ridges. For ordinary buildings, look for the repeated roof shapes and finishes that identify the district. Carry mapped attributes into the scene and record which shapes, heights and finishes come from family estimates.
3. Use the existing district family where it reproduces those cues. When a specific building needs its own layout, bind a plan to its stable footprint ID through the area's `roof_plans_file`, or include the roof in its architectural recipe. The [central roof catalog](../configs/vilnius-central-roofs.json) shows how adjacent wings can have distinct finishes while sharing one footprint.
4. Open the normal oblique game view with labels hidden and the surrounding block visible. Compare it with the reference at that scale. Record the camera, capture, source, which cues are legible, and any unresolved discrepancy in the area review. If the distinctive cue disappears at this distance, revise the geometry or finish and repeat the check.

For example, the Kudirka view should show the G9 glazed strip beside its green pitched wing, the government building's open court and the open surface of the square in the same frame. On Vokiečių Street, pitched ranges should follow the street and turn around the courtyards across several properties.

## Roof geometry budget

Irregular hipped ranges (courtyard blocks, bent wings) are cut on a metre grid so that neighbouring triangles share
slopes. Most of those cells lie on one plane: a slope band rising from one straight eave, or the plateau above the
hip run. `fabricRoof` merges them (`mergeCoplanarCells` in `game/src/fabric-roofs.js`). It groups triangles whose
three vertices share one normal and one height plane, walks each group's outline and triangulates it again. Every
outline vertex is kept, so the edges the neighbouring cells see do not change. Height, normal, planar UV and colour
are linear on a plane, so the merge is lossless. A group whose outline cannot be walked into closed loops, or whose
new triangles do not cover the same area, keeps its cells. Far parents from L2 up also coarsen the grid
(`roofGrid`); that is not lossless and is reviewed at their distance (docs/evidence/ux-mobile/REPORT.md 23–24).

Measured on the old-town leaves (December 2026 bundle):

- vertices 32–37 % lower on the heavy leaves (4,3: 793 k → 537 k; 3,3: 705 k → 456 k);
- geometry arrays 35–38 % smaller (4,3: 40 → 26 MB);
- L1:2,1 output 62 → 47 MB;
- leaf build time about the same, from +0 to +23 %.

Acceptance for every detailed area, and again when the roof generator changes:

1. **Lossless.** `game/tests/building-fabric.test.js` compares heights and normals of merged and unmerged roofs at
   regular points. A pixel diff of the normal gameplay camera against the build before the change stays below
   0.1 / 255 mean.
2. **Roof recognition** (section above), unchanged at the gameplay camera.
3. **Leaf budget on the phone profile:** at most 600 k vertices and 30 MB of geometry arrays per leaf (the
   `computeTile` output). Measure it with the viewer's own generator in Node, as `game/scripts/bake-parents.mjs`
   does. A leaf over budget means the district needs a coarser family or a split tile before it ships, not after
   the phone has been killed.

The budget is checked whenever a tile bundle is made: `./city build AREA --tiles` and `./city export-tiles`. They run
`game/scripts/tile-budget.mjs <bundle>`, which builds every leaf with the viewer's `computeTile` in Node, with the
phone's lean settings, on worker threads. It writes vertices, geometry MB and build time per leaf into `scene.json`
as `metrics.tile_geometry`, prints the heaviest leaf, and lists every leaf over budget and every leaf the generator
could not build. `--strict-tile-budget` turns those lists into a failed build. `--no-tile-budget` skips the check.

Checked on December 7, 2026, after the merge. No leaf is over budget.

| Bundle | Leaves | Heaviest leaf | Time |
|---|---|---|---|
| City (`vilnius-tiles`) | 289 | 4,3: 537 k vertices, 22.1 MB | 4 s on four threads |
| Pilot | 16 | 315 k, 13.3 MB | |
| West | 8 | 135 k, 7.1 MB | |
| Akropolis, exported with `--strict-tile-budget` | 4 | 30 k, 1.2 MB | |


The [Vilnius area rules](../configs/vilnius-building-fabric.json) describe local architectural contexts. Area defaults and hand-drawn WGS84 zones resolve once during the build. They approximate the transitions between street fabrics. Footprint area comes from the source adapter in Lithuania TM (EPSG:3346). Mapped building type, wall material, area and existing height refine the choice within a zone. A new detailed area can start with the mixed context. The game reads the resulting family and roof from each feature in the version 1 scene.

- GRPK or OSM supplies the footprint, including interior rings. OSM roof shape and available exterior finish tags retain their source links. GRPK scenes use their existing conservative one-to-one OSM attribute matches. Source terms and acquisition receipts are recorded with each scene. [GRPK catalog](https://data.gov.lt/datasets/1302/?resource_version=1684) · [OSM attribution and ODbL](https://www.openstreetmap.org/copyright)
- A missing roof shape gets a family estimate. A stable feature ID selects illustrative finishes where the map lacks them. The viewer generates windows, doors, balcony stacks, panel joints, roof surfaces and small roof fixtures in local metres. These details represent visual character. Individual openings, roof pitches, equipment and entrance locations are synthetic. Door positions carry no routing evidence. The architectural references come from the project’s earlier [residential](references/residential-ensembles.md) and [central street](references/streetscapes.md) studies.
- Pitched surfaces are clipped to each polygon and its holes. On irregular hipped ranges the slope rises from the nearest street or courtyard eave. Flat office and apartment roofs can carry a small plant enclosure. All parts stay selectable with their parent footprint. The height filter uses the existing height evidence.
- The twelve detailed scenes contained 2,906 ordinary building instances at the checked snapshot. Of these, 456 had a recorded roof shape and 2,450 received an estimated shape. Mapped exterior finish tags were available on 171. The municipal street atlas opens these models inside its detailed scene footprints. Additional municipal street tiles have street geometry only.

The browser checks selected an ordinary building in each of the three named views and the pilot, switched the height palette, and hid and restored buildings. The Old Town scene and source manifest rebuilt byte for byte from the external cache.

## Significance and recognition

Assess who uses a place as a visual reference before choosing its geometry. A city visitor guide, a published photographic itinerary, a repeated skyline view or a principal civic gathering place can support city-wide significance. An architectural atlas, a district history or an operator’s description can establish a district anchor. Ordinary stops, playing fields, interior collections and congregations in shared premises often have local significance. Record the source, the scale of significance and the visible cues separately from the A/B/C construction decision. An institution can have city-wide importance while sharing an ordinary exterior.

For a city landmark, identify its familiar public approach and at least two features that distinguish it from neighbouring buildings. Inspect the outline, roof profile and the relationship between the building and its surroundings with names hidden. Check a second approach or wider view to see whether those features survive the change in scale. For a district anchor, check the roof and the entrance, material or massing that residents would use for orientation. For a local site, match its footprint, use and position in the block. Spend detail on a feature when losing it would make the place look like a different building. Record uncertain dimensions and any unverified cue.

The Vilnius inventory can reserve one of the next review slots for a sourced city landmark through `recognition_leads`. Each entry specifies the mapped candidate, precedence, rationale and references. The other slots still draw on churches, shopping centres, architecture catalogues and district coverage. Recognition is an editorial assessment until tested with independent players.

Education exteriors use the same footprint and roof renderer. The [education guide](EDUCATION.md) records site matching, local references and the game-camera review.

## Generic towers and domes

Most landmark recipes are written for one building, with its colours and proportions in code. Two recipes take everything from data, so any city can model a church silhouette without writing code: `tiered_tower` and `domed_drum` (`harness/landmark_generic.py`). Name one as the `recipe` of an architecture entry and put its values under `params`. Either recipe draws both `towers` and `domes` when both lists are given, as for a twin-tower front with a dome over the crossing. The model replaces the target building, so give it a `body` unless the target is a freestanding tower.

**Common keys**
- `body` (optional): `height_m`, `color`, and `roof` with `kind` `flat`, `gable` or `hip`, plus `height_m`, `color`, optional `ridge` (`long` or `short`) and `gable_color`. The walls follow the mapped footprint. A pitched roof covers the footprint's oriented rectangle (Estimated).
- A church body usually needs a nave of its own, a front and lower wings. Any of these keys switches the body to that form; without them it stays as above.
  - **Axis.** `s` runs along the ridge from the front end inwards; `c` runs across it, positive to the right of a viewer facing the front. The front end is the end of the oriented rectangle nearer the `front.at` anchor or anchors, else the towers' anchors.
  - **Roof extent:** `roof.start_m`, `roof.end_m`, `roof.width_m` and `roof.offset_m`. The pitched roof covers `s` from `start_m` to the length less `end_m`, `width_m` wide about `offset_m`. Start it behind the front towers, so they stand clear of the roof and keep their openings.
  - **Nave walls** are the footprint inside that width, from the front to the roof's end, at `height_m`.
  - **Wings.** Every other substantial piece of the footprint is a wing: a side chapel, a sacristy, an apse. `wings` sets their `height_m`, `color` and `roof` (`flat`, `gable` or `hip`, each pitched over its own piece). A small dome over a wing is one more `towers` entry, with one drum tier and a `dome` cap, at an anchor on the wing.
  - **Front:** `front` with `height_m`, `color`, `depth_m` (2), `setback_m` (0), `width_m` and `offset_m` (the roof's by default). It is a wall across the nave at the front end, between or in front of the towers. `top` crowns it: `kind` `flat`, `pediment`, `stepped` (`steps`, 3) or `curved` (`segments`, 8), with `height_m` and optional `color` and `width_m`. `openings` is a list of rows, each with `width_m`, `height_m`, `sill_m`, `color` and `across_m` (offsets from the front's centre), drawn on the outer face.
- `at`: an anchor name from the entry's `anchors`. Without it the part stands on the footprint centroid.
- `yaw_deg`: overrides the default orientation, which is the footprint's long side.
- Colours are six-digit hex values. Any unknown kind or missing key stops the build with the target's id.

**`tiered_tower`**
- `towers` is a list of towers. A key given at the top level (`tiers`, `cap`, `finial`, `base_m`) is the default for every tower.
- Each tier in `tiers` has:
  - `plan`: `square`, `octagon` or `round`;
  - `width_m` (across the flats) and `height_m`;
  - `color`;
  - optional: `top_width_m` for a taper, `cornice` (`height_m`, `overhang_m`, `color`) and `openings` (`width_m`, `height_m`, `color`, `sill_m`), one per face, or on `count` evenly spaced faces (required on a round plan).
- `cap`:
  - `kind`: `spire`, `cone`, `pyramid`, `dome`, `onion`, `lantern` (dome, open drum, small dome), `baroque` (helm, open drum, small onion) or `flat`;
  - `height_m` and `color`;
  - optional: `width_m`, `sides` and `lantern_color`.
- `finial` (optional): `height_m`, `color`, and optionally `cross`, `orb_m` and `radius_m`.
- `base_m` lifts a tower onto a roof or a facade; at 0 the first tier starts below ground, as walls do.

**`domed_drum`**
- `domes` is a list of domes. Each has:
  - `base_m`, the drum's foot above ground;
  - `drum`: `plan` `round` or `octagon`, `width_m`, `height_m`, `color`, and optionally `cornice` (`height_m`, `overhang_m`, `color`: a ring at the drum's top) and `openings` (as on a tier; `count` on a round drum);
  - `dome`: `profile` `hemisphere`, `onion` or `pointed`, `height_m`, `color`, and optionally `ribs` (`count`, `color`, `segments` (8), `radius_m` (0.14, half the rib's base), `top`). Each rib is a raised ridge that follows the true profile and stands clear of the shell's facets;
  - optional: `lantern` (`width_m`, `height_m`, `color`, `openings` one per face of its eight, and a `cap` like a tower cap), `crown` and `finial`;
  - `crown`: `height_m`, `width_m`, `arches`, `color`, `orb_m`, optionally `arch_radius_m` (0.07) and `band_m`: a band with arches closing on an orb. `core` (`color`, optional `width_m`, `height_m`, `sides`) fills it with a solid bulb inside the bands.
- A cap wider than what it stands on (`width_m` over the tier or lantern below) closes as a hemisphere mesh with an eave, `sides × max(3, sides / 4) + 2` vertices (38 on 12 sides), instead of a sphere whose lower half would hang below in a sawtooth. A cap no wider keeps its sphere.
- A round drum turns with the dome's sphere, so its top ring is the dome's equator and nothing of the dome's lower half shows. A round drum therefore needs a `round_sides` that is a multiple of 4.
- `round_sides`, at the top level of `params`, sets the smoothness of round parts: 16 for towers and 20 for domes by default.

**`heritage_block`** (`harness/landmark_heritage.py`): palaces, monasteries, chapels and courtyard buildings whose silhouette is the body itself.
- **Walls** follow the mapped outline and its courtyards. Required: `height_m` (eave) and `color`. Optional: `trim`, a `base` (`height_m`, `color`) and `storeys`.
- **`windows`**: `bay_m`, `width_m`, `height_m`, `color` and `arched`, drawn in rows per storey on every side longer than 2.2 m.
- **`roof`**: `pitch_deg`, `max_rise_m`, `color` and `top_color`. The roof is a distance field: each point rises with its distance to the nearest wall. That gives a true hipped roof on a convex plan, sensible slopes on L, U and courtyard plans, and a flat top where the rise reaches `max_rise_m`. Rings of the inward buffer every 0.9 m carry planar facets, so the cost grows with the perimeter, not the area. An L plan of 40 × 30 m costs about 1,300 vertices.
- **`murals`** (`toward` an anchor, `colors`, `panel_m`) replaces the windows of the sides facing that anchor with painted panels, for example a courtyard of street art.
- **`walls`**: free-standing walls along anchor polylines (`line`, `height_m`, `thickness_m`, `colors`), for example roofless ruins.
- **Far city:** the recipe declares a hipped body at `height_m` plus its rise.

**Facade family in office quarters (2026-12-15).**
- **Large homes.** An `apartments`, `residential` or `dormitory` building that is large enough for the office family in an office quarter (15 m or more, or 500 m² or more) gets the plaster family with its flat roof. It no longer gets a curtain wall: 55 homes, among them 24-storey residential towers, had read as office glass.
- **Hotels** of 20 m or more get the office family, as offices do.
- **A sourced exception** is a `wall_material` on the building's landmark entry (`glass` maps to the office family), as for Europa Square Apartments.

**Vertex cost per instance.** These are the vertices the game builds, from the formulas in `part_vertices`, which match three.js. Tests in `tests/test_landmark_generic.py` check them.
- **A tiered tower: 615 vertices** with:
  - two square tiers with one cornice;
  - an octagonal tier;
  - four openings;
  - a baroque cap;
  - a finial with a cross.
- **A domed drum: 550 vertices** with:
  - a hemisphere on a 20-sided drum;
  - a lantern with a small dome;
  - a finial with a cross.
- **The same dome with 8 eight-segment ribs and an 8-arch crown: 1,359 vertices.** The ribs are one mesh of 3 × (segments + 1) vertices per rib (216 here); the crown's arches are 448. Use crowns only where they are the recognisable cue.
- Further costs:
  - a drum cornice is one more drum cylinder (124 on 20 sides);
  - each opening is 24;
  - a crown core is a sphere (153 on 16 sides).
- A gable body adds 4 vertices per footprint edge plus a few for the roof.
- A nave body adds the wings' walls (4 per edge) and roofs, and a front:
  - the front wall is a box (24) plus 24 per opening;
  - its top: `pediment` 14, `curved` 18 + 4 × segments (50 at 8), `stepped` 24 per step.

**In the far city.** The massing level does not extrude a generic recipe's footprint to the building's `height_m`. `massing_proxy` (`harness/landmark_generic.py`) runs the recipe and takes what it declares:
- the footprint at `body.height_m` plus the roof rise, with the body's roof (gabled, hipped or flat);
- each tower and dome as a 4-, 8- or 12-sided prism at its anchor, up to its cap or lantern top. The finial is left out. The roof follows the cap: pyramidal, conical, dome or onion.

A church costs a few dozen vertices this way. Another recipe can opt in by declaring `model.massing` the same way.

Give the building two heights in `building_overrides`:
- `height_m`: the body's roof top;
- `top_height_m`: the finial (see the district queue's height rule).

**Worked example.** A brick parish church with one west tower. Its footprint is a mapped building; the tower's position is an anchor read from the map; the heights come from one photograph and the storey count, so all values are Estimated.

```json
{
  "target": "building-osm-way-123456",
  "recipe": "tiered_tower",
  "name": "Parish church",
  "anchors": {"tower": [12.4931, 41.8902]},
  "params": {
    "body": {"height_m": 11, "color": "#a65e46",
             "roof": {"kind": "gable", "height_m": 6, "color": "#6f3b2e"}},
    "towers": [{"at": "tower",
                "tiers": [{"plan": "square", "width_m": 6, "height_m": 18, "color": "#a65e46",
                           "cornice": {"height_m": 0.4, "overhang_m": 0.25, "color": "#d8cbb8"}},
                          {"plan": "octagon", "width_m": 4.5, "height_m": 5, "color": "#a65e46",
                           "openings": {"width_m": 1.0, "height_m": 2.4, "color": "#2b2622"}}],
                "cap": {"kind": "spire", "height_m": 14, "color": "#4f5a5c"},
                "finial": {"height_m": 1.8, "color": "#c2a35a", "cross": true}}]
  },
  "evidence": "Footprint observed (OpenStreetMap). Heights estimated from storeys and one photograph; colours sampled from the same photograph (Estimated).",
  "sources": ["https://www.openstreetmap.org/way/123456"]
}
```

A second tower is a second item in `towers`, with its own anchor. A dome over a crossing uses `domed_drum` with `"domes": [{"at": "crossing", "base_m": 14, ...}]`. Check the result from the gameplay camera beside the photograph, as in the roof recognition review above.
