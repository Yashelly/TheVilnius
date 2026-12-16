# Business signs

Status, December 15, 2026 (later): the generic pilot is off outside verified retail cases. `pilot` and `justiniskes-estate` set `verified_only` with `retail_file: vilnius-retail.json`, so only the signs the [retail profile](RETAIL.md) verifies are drawn (Maxima X, Gedimino pr. 18); hotels and all lodging are skipped everywhere (`lodging_excluded`), because Codex owns hotel signs. Earlier the same day: ported onto the full-ring integration (branch `claude/signs`); the game draws the city form (`game/src/business-signs.js`). Enabled only in the `pilot` window (Gedimino pr., Vilniaus g., Pylimo g.) and `justiniskes-estate`; citywide rollout waits for review. Earlier status, December 12: a pilot on its own branch (`harness/business-signs`). Viktoryia approved three things:
- a pilot on Gedimino prospektas, Vilniaus g. and Pylimo g.;
- checking nine chains against real exteriors;
- keeping the ground-floor bands if their measured cost is small.

The harness writes the data. The tile session writes the game side; see [What the game does with business_signs](#what-the-game-does-with-business_signs).

## Inventory

`read_premises` reads named premises from the OSM extract of the city's inventory (`vilnius-inventory.json`: the Geofabrik Lithuania extract):
- **Keys:** `shop`, `amenity` (cafés, restaurants, bars, pharmacies, banks, cinemas and similar), `tourism` (hotels, hostels, guest houses), `office` and `craft`.
- **Fields kept:** name, brand and `brand:wikidata`, level (`level` or `addr:floor`), `addr:street`, and whether the premise is the building itself.
- **Geometry:** points, and closed ways taken at their centroid.

A premise's street is its `addr:street` (Observed). Otherwise it is the nearest named road within 30 m (Derived). A pilot scene keeps only premises on the configured streets (`business_signs.streets`). Without `streets` the whole bbox is used, which is the normal case for an area; an empty list selects no premise. Street names always come from the extract, because a scene may carry English road names.

Left out, each counted with its reason:
- premises above or below the ground floor (except lodging);
- premises more than 12 m from any footprint;
- premises with no street-facing facade free at sign height;
- tier-1 signs with no wall strip that takes 0.6 m letters.

## Tiers

### Tier 1, building name signs

**Which premises.** Only a commercial premise of large format:
- the kinds: hotel, supermarket, mall, department store, cinema, bank (fuel stations carry their own canopy and pylon signs from the fuel module, so they are not premises here);
- a hotel qualifies only where it is its building's main use: the host is tagged `building=hotel`, the premise is the building, its own footprint covers at least half the host, or the host carries the hotel's name (`main_use`). A small hotel in a mixed building is tier 2;
- any other premise qualifies if it is mapped with a footprint of its own, or if it is a chain branch with no small-format marker in its name (`small_format_markers`: Express, Mini, Go, Minimarket).

Offices and public buildings never get letters by rule. A mapped sign or a recorded exterior may add them as Observed evidence.

**Facade.** Facades on the premise's own street come first (its `addr:street`, else the nearest named road; road names from the extract; pedestrian and living streets count). Among them, the longest street-facing segment of the host footprint, at least 6 m long, that is free at sign height:
- **Street-facing:** a road within 18 m of a point 6 m out from the segment.
- **Free:** from three points of the segment, the outward ray meets no other footprint at least as tall as the sign within 15 m. The ray stops at the first street centreline it crosses, because a building across a street faces the sign and does not block it.

**Height.** The sign sits on the game's own wall strips, never across a window. The facade layout is ported from `game/src/fabric-materials.js` (paintFacade) and `building-fabric.js` (appendOrdinaryBuilding): per facade family, where the window opening sits in each storey, and the storey count. The strip is chosen in this order:
1. the parapet above the top window row, if the letters fit there;
2. else the strip between the two top rows;
3. else the larger of the two, with the letters lowered to fit, down to 0.6 m;
4. else no sign.

A curtain wall (the `office` family) takes the letters on the top storey's glass. Letters are 1.0–1.6 m tall: the building height divided by 20, clamped to that range, then lowered to fit the strip. The sign is lifted by the difference between the building's base (the highest ground under its footprint) and the ground at the sign.

**Look.** Letters only, in the chain's letter colour, standing on the wall or the glass. A backing plate is drawn only where the chain's own sign is a plate (`plate: true`).

### Tier 2, the ground floor

Viktoryia decided on December 12 to draw tier 2 **only at chain premises**:
- **What is drawn.** A thin fascia, at most 0.45 m tall and 0.06 m deep, on the game's wall strip between the ground-floor openings and the first-floor ones. It is lifted by the footprint's base, as tier 1 is.
- **Colour.** The lightest colour the chain's recorded exterior shows (Observed), else the chain's lighter colour (Estimated).
- **Without a chain colour,** a premise gets no fascia. It stays in `metrics.business_signs.inventory_only` with the reason, so facts and a later review can use it.
- **Dark fascia.** A dark fascia is drawn only where the profile records one (`dark_fascia`).
- **No shopfront plate.** None is drawn over the facade's own windows.
- **The old style** (dark band, chain stripe, shopfront plate) remains as `tier2_style: band` for comparison only. The lightened kind palette remains behind `TIER2_SYNTHETIC`, off.

### Blade signs

The rule and the colours are kept, but the output leaves them out (`BLADES_DRAWN = False`). At 0.7 m they are below what the gameplay camera resolves. They return only with a near-camera detail level.

## Evidence

- **Observed:**
  - the premise's kind, name, brand, level and address (OSM);
  - the facade tags of a host (OSM, with element version and date in `facade_evidence`);
  - chain colours, plate or letters, and sign placement read from a recorded exterior (`exterior` and per-field `colour_status` in [the city profile](../configs/vilnius-business-signs.json)). The profile keeps a reference and the values read, not images.
- **Derived:**
  - the host building;
  - the street;
  - the street-facing free facade;
  - the window rows (`WINDOW_ROWS`);
  - the facade family (`building_fabric.fabric_preview`: the fabric rules, applied before the fabric stage runs).
- **Estimated:** band, plate and letter sizes; the colours of chains without an exterior; the small-format words.
- **Synthetic:** the colours by kind (shop, amenity, tourism, office, craft, default).

### The nine reviewed chains

References were retrieved on December 12, 2026 from Wikimedia Commons.

| Chain | Reference | Read | Status |
|---|---|---|---|
| Maxima | Vilnius old town, 2012 (CC BY-SA 3.0) | blue letters `#4861b3`, red X `#d73b44`, on the wall, no plate | Observed |
| Rimi | Rimi Hyper, Vilnius (CC0) | white letters on red fins, no plate | letters Observed; red hue Observed, value Estimated (night photograph) |
| IKI | Jogailos g. 12, 2026 (CC0) | a plate: yellow rhombus `#eee54f`, green letters `#6e9a50`; frames `#3d6138` | Observed; replaces the red estimate |
| Lidl | Rasų g., 2026 (CC0) | logo plate on the pylon and the facade end, no wall letters | plate Observed, colours Estimated |
| Circle K | Viršuliškės, 2018 (GFDL) | white letters on red `#e62e32`, orange stripe `#ed8d2a` | Observed |
| Neste | a station in Lithuania (CC BY-SA 3.0) | blue fascia `#27529a`, white letters, green columns | Observed; weak (not Vilnius, older identity) |
| Gintarinė vaistinė | Vilnius old town, 2013 (CC BY-SA 3.0) | white letters on an orange-brown plate `#a96745` in a light band | Observed |
| Eurovaistinė | Naujamiestis, 2012 (CC BY-SA 3.0) | red plate `#98474d`, white letters, green cross | Observed; weak (2012); replaces the green estimate |
| Ibis | brand standard: Beauvais, 2014 (CC BY-SA 3.0); Hong Kong, 2018 (CC BY-SA 4.0) | an international chain with the same sign everywhere: a red plate `#cb3e41` with white lowercase letters (drawn in capitals) | Derived (brand standard); no Vilnius photo; the building's facade stays its own evidence (OSM way/624813769: lightgrey, 7 levels, flat) |

**Chains lifted from Codex's proposal** (December 12, `business-signs-proposal.json` on `codex/justiniskes-detail`). Licences were checked through the Commons API. Hue and arrangement are Observed; values were read by eye.
- **Moved from Estimated:**
  - Camelia: an older treatment, verify the modern identity;
  - Benu: a Baltic analogue from Salacgrīva;
  - Hesburger: another location;
  - Lietuvos spauda: a historic kiosk.
- **New entries:**
  - Norfa XL;
  - SEB, Swedbank and Luminor: colours from branch facades; ATMs are not premises;
  - Omniva: a parcel-locker fixture, recorded with `no_fascia`, so it never gets a sign on a host wall.
- **Reference only:** Topsport, a copyrighted news photograph, kept as a link in `references_only`.
- **Not changed:** IKI, Rimi, Maxima, Eurovaistinė, Gintarinė vaistinė and Neste keep the values of the morning review.

The Courtyard by Marriott is not a configured chain. Its facade tags are recorded: OSM way/488934056, black glass, 7 levels, flat roof.

## What a second city supplies

Nothing by hand:
- OSM gives names, kinds, brands, levels and addresses everywhere;
- the facade layout comes from the game.

Optional: a city profile with chain colours (by `brand:wikidata`), plates, small-format words and recorded exteriors. Without it, every premise takes the colours by kind, and tier 1 still applies by kind and format.

## Scene and tiles

### Scene section

`scene.business_signs` is a FeatureCollection, version 1, with one feature per host building:

| Field | Meaning |
|---|---|
| `id` | `signs-<building id>` |
| `geometry` | Point (WGS84 lon, lat) at the host footprint's centroid: the parts' origin |
| `properties.kind` | `"business_signs"` |
| `properties.parts` | the parts, below |
| `properties.tier1`, `tier2` | premises drawn in each tier |
| `properties.premises[]` | one record per premise: `osm`, `name`, `kind`, `brand`, `tier`, `street`, `street_source`, `ground_floor` (Observed/Derived/Estimated), `chain`, `named`, `parts`, `vertices`, `main_use` (a hotel's reason, "not the building's main use", or "unknown" for other kinds), `fascia`, `facade` (segment, length, strip, letter height, plate) |
| `properties.sources`, `evidence` | OSM element URLs and the evidence line |

### Tiles (`harness/scene_tiles.py`)

- `business_signs` is a feature section. Each record is placed in the leaf of its own point.
- The leaf's render record is **one merged model** (`merge_business_signs`):

| Field | Meaning |
|---|---|
| `kind` | `"business_signs"` |
| `origin` | [lon, lat] of the leaf square's centre: the parts' origin |
| `parts[]` | every sign's parts, centres moved to the origin |
| `members[]` | per host: `type`, `id`, `geometry`, `properties.kind`, and `start`/`count`, its range in `parts` |
| `vertices` | vertices the parts build (`business_signs.vertices_of`) |

- `props.business_signs[id]` keeps each host's full record, parts included. `reassemble` returns the scene exactly.
- The manifest counts per leaf gain `business_signs` (hosts) and `business_sign_vertices`.
- A leaf without signs carries no `business_signs` key, so bundles without signs are byte-identical to before.
- `base_layer.py` writes nothing for signs.

### The sample form, and why it is not the city's

`business_signs.form: "sample"` hangs each host's model on a `memorial` point as an architecture spec. It exists so a single-scene preview can show signs before the game draws the city form.

That form reaches far parents. `hlod.js mergeTiles` copies every child's architecture into the parent, and only parts smaller than `dropSize(L) = 0.5·2^(L−1)` m are dropped. A 6 m band therefore survives up to about L4–L5. The note sent to Viktoryia, which said the sample never reaches far parents, was wrong for this form. The city form has no such path.

## What the game does with business_signs

The game reads `render.business_signs` on a leaf and builds one mesh from `parts`. Each part is positioned from `origin`:
- `center` is [east, up, south] metres from the projected origin;
- `up` is metres above the terrain at each vertex, as landmark parts are based (`landmarkGeometry` baseAt);
- `yaw` (radians) rotates the part about the vertical axis before it is placed, as `geometryForPart` does;
- every part has `color` (sRGB hex) and `tier` (1 or 2).

| Part | Kind | Geometry | Units and values |
|---|---|---|---|
| Ground-floor fascia (tier 2, chains only) | `box` | BoxGeometry(`size`) | [length, ≤ 0.45, 0.06] m; length 2–8 m (8 for supermarkets, else 6, capped by the segment); centre on the wall strip above the ground-floor openings (about 3.4–5.5 m up), 0.05 m out; the chain's colour |
| Building-sign plate (tier 1, plate chains only) | `box` | BoxGeometry | [letters width + 1.2 (at most segment − 0.6), letter height + 0.6, 0.14] m; centre on the strip |
| Building-sign letters (tier 1) | `fascia-letters` | `fasciaLetters(text, height)` (station-lettering.js): a 5-row glyph grid, one cell = height/5, centred on `center`, flat in the local xy plane facing local +z | `text` capitals A–Z and space (diacritics fall to the base letter, Š has its caron); `height` 0.6–1.6 m; 0.175 m out from a plate, 0.06 m out from a bare wall or glass |

Rules the game must keep:
1. **Leaf only.** Never in a parent or the base layer. `hlod.js mergeTiles` and `hlod-bake.js slimTile` exclude `business_signs` explicitly, so a later change cannot add it by accident.
2. **One draw call per leaf.** All parts go into one BufferGeometry with vertex colours and one shared material, kept out of the landmark batches. The geometry is counted in the tile budget and in the release accounting like any other leaf geometry, and released on unload.
3. **Night.** The signs take the night tone of the facade. No glow, unless the night-lighting inventory lists that sign; it lists none today.
4. **Not a pick target in the normal view.** A plain click goes to the building behind, so the details block stays about the building and the camera does not move. In survey mode the inspector may resolve a part to its member (by `start`/`count`) and show `props.business_signs[id]`. Showing a premise in the building's details would be a line in the facts file, a later step.
5. **Switch.** Three states, from the device profile or the URL:
   - off: nothing is built;
   - tier 1: only parts with `tier == 1`;
   - both: all parts.
   The tier filter applies while building the buffer, so frame time and draw calls compare on the same bundle.

**Implemented (2026-12-15).** `game/src/business-signs.js` builds the leaf mesh (`signsGeometry`), adds it on the leaf's `added` event and disposes it on `removed` (`game/src/tiles.js`). The mesh joins the leaf's `buildingBatches`, so the buildings-off control hides it, and sits in a holder hidden beyond `SIGNS_FAR_M` (450 m) camera distance. The switch is `?signs=0|1|2`, else the device profile's `businessSigns`, else 2. The geometry's bytes are added to the leaf's GPU estimate when it is built; the next measurement traverses the group. Tests: `game/tests/business-signs.test.js`.

Files this touches (tile session, as planned): a new `game/src/business-signs.js`; `game/src/tiles.js` (leaf add and remove, like `outdoor-advertising`); `game/src/hlod.js` and `game/src/hlod-bake.js` (the exclusion); `game/src/architecture.js` or `station-lettering.js` (reuse of the part geometry); the switch where the device profiles live.

## Budgets

The phone budget is 600,000 vertices and 30 MB of geometry per leaf. Signs add one draw call per leaf that has any. Pilot figures: the pilot report. The densest leaf (3,3: Gedimino pr. east, Vilniaus g. and the old town) has 3,576 sign vertices (0.60 %) and 17.1 KB of render.

## Diagnostics

The per-street figures exist only for a pilot with `streets`. Every run reports these counters in `metrics.business_signs`: `premises`, `drawn`, `tier1`, `tier2`, `tier2_not_drawn`, `skipped` (with reasons), `inventory_only`, `no_strip`, `no_facade`, `no_building`, `skipped_upper` and `hosts_without_drawn_signs`. A failure inside the step names the premise's OSM id, its name and kind, and its host building.

The sample form (`form: "sample"`) exists only for single-scene preview frames. City data is always the city form.

## Build

```sh
./city build signs-street-gedimino --offline
./city export-tiles signs-street-gedimino --out generated/signs-street-gedimino-tiles.noindex --no-bake --origin city
```

Each per-street scene (`signs-street-gedimino`, `signs-street-vilniaus-north`, `signs-street-vilniaus-south`, `signs-street-pylimo`) builds in 10–20 s at nice. The two-street scenes `signs-pilot-north` and `signs-pilot-south` hold the same premises together. The `-preview` variants use the sample form, and the `-0` variants carry no signs, both for frames.
