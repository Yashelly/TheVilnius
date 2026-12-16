# Night lighting inventory

Which buildings and structures are lit at night, what part of each is lit, in what colour and how strongly, and on
what evidence. The inventory is district work: run it for every detailed district and for every city, as the fuel
station, education and fountain inventories are run. The game draws it under `?night=2` (the night look under
review, report); the default look does not read it.

## The stage

`harness/night_lighting.py` `inventory(objects, profile)` is pure: candidate objects of one or more districts and the
city profile in, records and counts out. It will be wrapped as a registered stage. The command assembles the
candidates and writes the catalog:

```sh
./city night-lighting vilnius --offline --scene game/dist/generated/vilnius-tiles
# A second configured area: the city's sources and profile cut to the area's bounds, joined to its own scene.
./city build town-hall --offline --tiles --output /tmp/areas
./city night-lighting vilnius --offline --area town-hall --scene /tmp/areas/town-hall-tiles --out /tmp/town-hall-night-lighting.json
```

- **Candidates** come from the city's cached OSM extract inside the municipal district boundaries: buildings (areas
  with `building`), bridge decks (`man_made=bridge` areas), named towers (`man_made=tower|communications_tower`) and
  monuments (`historic=monument|memorial`, without plaques, stumbling stones and memorial stones). A POI node or a
  site area lends its `amenity`, `tourism`, `shop`, `office`, `heritage`, `wikidata` and `historic` tags to the
  building it lies in: a hotel or a shopping centre is often a node inside an untagged footprint.
- **Scene join.** With `--scene`, each OSM building is joined to the detailed scene's footprint (same OSM ID, else the
  footprint covering at least half of it) and each bridge to its deck outline (`osm-way-<id>-bridge-0`). Footprints
  that carry authored architecture are the landmark tier. Records without a scene footprint keep their mapped point.
- **District.** The municipal district (seniūnija) containing the object's representative point.

City configuration: `night_lighting_profile_file` (rules, reviewed entries, sources) and `night_lighting_file` (the
catalog written). Vilnius: [profile](../configs/vilnius-night-lighting-profile.json) ·
[catalog](../configs/vilnius-night-lighting.json).

## Order of evidence

An object takes the strongest evidence available. A rule never overrides a reviewed entry.

1. **documented**: the city lighting operator and the municipality. Start from the operator's architectural lighting
   pages, annual reports and news, then the municipality's news. Record the page and its date. Vilnius: UAB „Vilniaus
   apšvietimas“ reports 61 objects relit in 2021 (8 houses of worship, 28 monuments, 12 public buildings, 5 bridges,
   8 public spaces) but names only the Town Hall and the Seimas Palace; its architectural department named ten
   objects in August 2025. No full object list or map was found.
2. **observed**: a dated night photograph with a licence (Wikimedia Commons first). The photo stage will add these
   in bulk; for now only objects checked by hand carry it. Note what the photograph shows: which faces, colour,
   evenness.
3. **derived**: the municipal lighting inventory the street lighting stage downloads
   ([STREET-LIGHTING.md](STREET-LIGHTING.md)). A fixture marked as a floodlight or as architectural, aimed at or
   mounted on a footprint, makes that building lit. **Vilnius has no such attribute**: the 40 fields of
   `DBO_Cinkuotos_atramosv2` describe supports (designation, construction, owner, condition, works, notes), the
   other layers carry IDs and street colour categories, and the festive layer holds power points for seasonal
   decorations. The profile records this under `derived`; nothing is derived. Check again for every new city.
4. **estimated**: category rules in the city profile. Each rule names its evidence (for Vilnius, the operator's
   counts by category). Estimated records are drawn at about half the strength of documented ones, so a wrong guess
   stays quiet. Keep the rules narrow: a rule should hit the object that carries the light, not a building that
   happens to share a tag with it (follow-up 3 thinned Vilnius from 583 to 414 estimated records; the report gives
   the counts per rule).

| Rule | Objects | Lit | Default |
|---|---|---|---|
| worship | the house of worship itself: a building mapped as, or containing, `amenity=place_of_worship` (≥ 60 m²); not calvary stations (`historic=wayside_shrine`), tombs or funeral chapels, nor a church-type building with no place of worship mapped (a shop or charity as tenant) | facade, rising from the base | warm 3000 K, 0.40 |
| landmark-public | state, cultural and university buildings of landmark tier (authored, or `heritage`/`wikidata`) | facade, rising | warm 3000 K, 0.35 |
| bridge | named bridge decks (≥ 300 m²) | railing strip | warm 3000 K, 0.35 |
| monument | named monuments and memorials | glow at the foot | warm 3000 K, 0.35 |
| tower | named towers with a height or a Wikidata item (TV, water); not viewing or plane-spotting platforms | crown | cool 5000 K, 0.25 |
| tower-crown | non-residential buildings of 60 m or more | crown (top storeys) on the wall's own finish | cool 5000 K, 0.25 |
| signage | named buildings with a mapped shopping centre, department store or hotel (≥ 1 500 m²), or a large-format shop (supermarket, DIY, furniture, car dealer and similar, ≥ 3 000 m²); not schools, colleges, ministries or other government offices | signage band (top storey) | cool 5000 K, 0.45 |

An estimated crown stays below every documented wash (0.25 against 0.55 and more) and lights the wall's own finish, so
its window pattern stays visible.

Housing gets nothing: the profile's `housing` list of building values is skipped before any rule.

## Record

```json
{"id": "osm-way-111866535", "name": "Vilnius Town Hall", "kind": "building", "district": "Senamiestis",
 "lit": "facade", "tint": "warm", "kelvin": 3000, "strength": 0.8, "falloff": "up",
 "status": "documented", "rule": "reviewed", "sources": ["operator-2021", "https://alkas.lt/..."],
 "footprint": "building-osm-way-111866535", "osm": "way/111866535", "point": [25.2869, 54.6775], "note": "..."}
```

- `kind`: building, bridge, tower, monument.
- `lit`: facade (wash), crown (tower top), signage (band in the top storey), railing (bridge strip at railing
  height), underside (strip under the deck edge).
- `tint` and `kelvin`: warm 2700–3000 K, neutral 3500–4000 K, cool 5000 K. Estimated unless a note says otherwise.
- `strength`: 0–1, the share of the wall colour added as light at full darkness.
- `status`: documented, observed, derived or estimated; `sources` are profile source keys or URLs.

The catalog's `summary` gives counts by status, by kind of light, by rule and per district, the ten districts with the
most lit objects and the Old Town; `unmatched_reviews` lists reviewed entries no candidate matched.

## Vilnius, 10 December 2026

432 lit objects from the 3 December OSM snapshot: 16 documented, 2 observed, 0 derived, 414 estimated; 132 in the
Old Town (Senamiestis). 263 are drawn on detailed footprints or deck outlines, the rest at their points or on the
backdrop. The command takes about two minutes and reproduces the catalog byte for byte from the cache. Counts per
district, the pictures and what could not be verified: report, follow-up 2
and follow-up 3.

## In the game (`?night=2`)

`game/src/night-look.js` loads the catalog with the city's configuration, only under `?night=2`.

- Buildings with a scene footprint: a wall wash on the ordinary fabric (`fabric-materials.js`) or the authored
  landmark (`architecture.js`). Facade washes rise from the base or are even; crowns light the top storeys of the
  wall's own finish (the storeys are measured on the wall's window grid when the tile gives neither floors nor a
  height); signage is a band in the top storey that glows by itself.
- Bridges: an additive strip along the deck's long sides (`night-structures.js`), at the deck height profile.
- Monuments, towers and lit buildings inside the detailed tiles without a footprint: a soft glow at the mapped point.
- Lit buildings beyond the detailed tiles: the base layer's backdrop walls take the wash (`backdrop-buildings.js`).

No lights are added and nothing casts shadows: every wash is emission scaled by the city's darkness.

## Review

- Look at the Old Town, a frame with several churches, a bridge and a district of office towers from the gameplay
  camera at 22:00, old against `?night=2`. Estimated objects should read softer than documented ones.
- List what could not be verified in the report; the photo stage takes the estimated records next.
