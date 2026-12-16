# City facts: a facts bundle separate from geometry

[Discovery cards](CARDS.md) describe the separate offline pass, editorial sources, transit links, preview and ten-building neighbourhood review.

The shape of the facts the game receives when a thing is opened a second time, how they are built and checked, and what another city must supply. This is the implementation of stage 2 (and the computed part of stage 1) of DETAILS-CONTENT.md; sections 4, 5.3, 5.4, 6 and 7 of that design are the specification. Wording, rounding, order, hide rules and the pattern a line must carry stay in the game's per-kind description (`ux-details`); the core facts carry values, their status and provenance. The optional cards extension also carries short editorial threads and navigation targets.

Written 2026-12-10 against `generated/vilnius-tiles` (scene version 3, 250 tiles, 6,134 buildings) and the external source cache.

## 1. Commands

```
./city facts vilnius                  rebuild from the external cache, offline; write the bundle and the diff report
./city facts vilnius --refresh        re-read every cached source (re-hash, re-verify receipts, drop intermediate extracts), rebuild, diff
./city facts vilnius --check          validate the existing bundle against the scene and the rules below; write nothing
./city facts west                     the second configured area, OSM and timetable only (section 8)
```

Options: `--builds DIR` (where built scenes are read, read-only), `--out DIR` (default `generated/<area>-facts` in this checkout), `--cache DIR`, `--accept-changes` (let a refresh through the 5 % gate, recorded in the report), `--pointer SCENE_JSON` (the scene manifest that gets the pointer; default: the scene the facts are built from), `--no-pointer` (neither write nor check it).

In this task `--refresh` reads only what is already in the external cache. No source is fetched over the network; a missing source fails the build.

The build fails when:

1. a fact or story has no source, or names a source that `sources.json` does not list;
2. a fact is keyed by an id that the scene no longer has (buildings, platforms), or a curated record names such an id;
3. a `Derived` or `Estimated` fact has no `method`;
4. a story is longer than 300 characters or has no source;
5. a refresh changes more than 5 % of the facts of one kind (section 6) while a source changed, unless `--accept-changes`.

## 2. Bundle layout

```
generated/<area>-facts/
  manifest.json                  version, scene checksum, sources, file index (the only file the scene points to)
  facts-<col>-<row>-<hash>.json  one per 500 m scene tile that holds a selectable thing
  city-<hash>.json               city totals, districts, pool denominators, ranks used by city lines
  routes-<hash>.json             per-route timetable facts (the network, not a tile)
  sources.json                   every source: name, URL, licence, retrieval date, checksum, record counts
  report.json                    counts per kind and status, address coverage, overrides, diff against the previous bundle
```

Tile files use the scene's grid (`tile_size_m`, column and row from `scene_tiles.Frame`), so the game loads a tile's facts with the tile it already knows, on the first second click in that tile. A view never loads more than the facts of its own tile, `city`, and `routes` (vehicles only). File names carry a content hash like the scene tiles, so a deploy replaces files without stale caches.

`manifest.json`:

```json
{
  "version": 2,
  "area": "vilnius",
  "built": {"date": "2026-12-10", "command": "./city facts vilnius"},
  "scene": {"path": "vilnius-tiles/scene.json", "sha256": "…", "version": 3, "tile_size_m": 500, "origin": [25.255, 54.7]},
  "service_date": "2026-12-04",
  "tiles": {"-5,5": {"file": "facts--5-5-1a2b….json", "sha256": "…", "bytes": 0, "gzip_bytes": 0, "things": 9}},
  "city":   {"file": "city-….json",   "sha256": "…"},
  "routes": {"file": "routes-….json", "sha256": "…"},
  "sources": {"file": "sources.json", "sha256": "…"}
}
```

**Manifest pointer.** Every `./city facts <area>` writes one field into the scene it built from (2026-12-11):

```json
"facts": {"file": "../vilnius-facts/manifest.json", "sha256": "<sha256 of manifest.json>", "built": "2026-12-04"}
```

- `file` is relative to the scene's directory, as the game resolves it against the scene URL (`game/src/main.js`), so
  `./city preview` (which serves all of `generated/`) finds `generated/vilnius-facts/` beside the tiles.
- The facts record the scene's checksum without this field (`city_facts.scene_digest`, the canonical encoding of the
  manifest minus `facts`), so writing the pointer does not make them stale.
- `./city facts <area> --check` fails when the scene has no pointer, when it leads elsewhere, or when its sha256 is not
  that of the current `manifest.json`. A tiled export rewrites the scene manifest from scratch and drops the pointer:
  run `./city facts` after every export.
- Deploy: `deploy/pack_scene.py` packs the files the facts manifest lists under `facts/` in the zip (each checked
  against its sha256; a stale pointer refuses to pack) and rewrites the packaged pointer to `facts/manifest.json`.
  `deploy/build.sh` unpacks it into `game/dist/generated/vilnius-tiles/facts/`. The host (Cloudflare Workers static
  assets) compresses JSON for clients that accept gzip or brotli, so no pre-compression is needed; `deploy/_headers`
  marks the two unhashed names (`facts/manifest.json`, `facts/sources.json`) `no-cache`, the hashed files cache like
  the tiles.

## 3. One fact

```json
{"value": 5, "status": "Observed", "source": "osm", "date": "2023-06-28"}
```

| Field | Required | Meaning |
|---|---|---|
| `value` | yes | a number, string, list or small object; never a sentence |
| `status` | yes | `Observed` (read from a source), `Derived` (computed from observed values), `Estimated` (a model's guess), `Synthetic` (invented, never rendered) |
| `source` | yes | one id or a list of ids from `sources.json`; curated facts use the id of the curated file |
| `date` | yes | the date of the source snapshot or of the observation (OSM element timestamp, register file stamp, timetable service date), not the build date |
| `method` | for `Derived` and `Estimated` | how the value was obtained, one plain phrase; the game's "counted from …" line is made from `source` and `date`, the method stays in survey mode |
| `scope` | no | `"map"` when the denominator is only the modelled part of the city ("counted on this map"); absent means the whole city source |
| `rank` | no | `{"position": 2, "of": 2848, "set": "streets with addresses", "by": "addresses", "leader": {"name": "Kryžiokų g.", "value": 477}}`; `position` 1 is the largest |
| `record` | no | the source's own record id (register `AOB_KODAS`, GTFS `stop_id`), to trace one value |
| `reviewed` | curated only | date a person last checked the value |

The game decides how a fact is worded; status signs and footnotes follow section 4 of the design.

## 4. Closed vocabulary of fact keys

Keys are city-independent. A key not in this table fails `--check`. **Reserved** keys are named now so curated files and later adapters use the same names; this task does not compute them.

### Building (`building-…` scene ids)

| Key | Value | Status · source | Notes |
|---|---|---|---|
| `name` | string | Observed · osm | only a mapped name; generated names are not facts |
| `address` | string label | Observed · rc-addresses or osm; Derived when inherited | inherited: `{"value": "Architektų g. 2", "status": "Derived", "method": "footprint touching an addressed footprint (0.5 m)", "via": "building-osm-way-…"}`, shown as "part of …" |
| `beside` | `{"address": label, "id": building id, "distance_m": n}` | Derived | a place, not an address: nearest addressed building within 25 m |
| `outbuilding` | `{"reason": "garages"}` or `{"reason": "area", "area_m2": 41.9}` | Observed (mapped type) or Derived (area < 60 m²) | lets the game decide what is selectable; the scene's selection is unchanged |
| `inside` | list of up to three premise names | Observed · osm | |
| `state` | `"abandoned"`, `"unused"`, `"under construction"`, `"ruined"` | Observed · osm lifecycle tag | absent when in use or unknown |
| `floors` | `{"floors": 5, "like": 125, "of": 321, "purpose": "Multi-apartment", "district": "Lazdynai"}` | Observed (count) with a Derived yardstick | yardstick counted from the whole building register; `floors` alone when no yardstick |
| `street` | `{"name": "Architektų g.", "key": "rc-1234567"}` or `{"name": …, "key": …, "distance_m": 34}` | Observed (from the address) or Derived (nearest named street within 60 m) | `key` finds the street's own facts in the tile's `streets` section (pass 2) |
| `nearest_stop` | `{"name", "stop": gtfs id, "distance_m", "routes": {"bus": [...], "trolleybus": [...]}}` | Derived · gtfs | straight line from the footprint centroid to every platform in the feed |
| `district` | `{"name": "Lazdynai"}` | Derived | point in district polygon; the district's facts are in `city` |
| `religion`, `denomination`, `operator`, `start_date` | string as tagged | Observed · osm | own OSM element; `religion` and `denomination` also from the only point of interest inside the footprint (a place-of-worship node in a church outline) |
| `lifecycle` | `{"disused:shop": "bakery", …}` | Observed · osm | lifecycle-prefixed tags as mapped; no interpretation |
| `wikidata` | `"Q1281237"` | Observed · osm | the OSM `wikidata` tag (first Q-id when several) |
| `kpd_ref` | `"1234"` | Observed · osm | OSM `ref:lt:kpd`, an identifier only: **no heritage claim** is made from it |
| `inception` | `{"year": 1801, "precision": "year"}` (`values` when Wikidata has several; the earliest is kept) | Observed · wikidata | **not written for a building older than 1800**: listed in `report.json` `measures.wikidata.held_for_review` (the cathedral's 1387 is the institution, not the building) |
| `architect`, `style`, `named_after` | `[{"id": "Q…", "label": "…"}]` | Observed · wikidata | English label, else Lithuanian; an unlabelled value is dropped |
| `wikipedia` | `{"lt": url, "en": url}` | Observed · wikidata | sitelinks as links only, no article text |
| reserved | `built`, `heritage`, `night`, `story` | | stage 3 and 4 |

### Stop (scene platform ids: `osm-node-…-platform-0`, `municipal-platform-…`)

| Key | Value |
|---|---|
| `name` | stop name in the feed |
| `name_in_scene` | the scene's own label (OSM or municipal register), so the interface can keep its label and the fact consistent; differs from `name` where the feed renamed the stop |
| `stop` | `{"stop": gtfs id, "match": "scene" or "nearest within 40 m", "distance_m"}` (Observed when the scene carries the GTFS id, Derived otherwise) |
| `routes` | `{"bus": ["7", "20"], "trolleybus": ["2"]}` serving it on the service date (refs repeat across modes, so they are grouped by mode) |
| `departures` | departures on the service date, with `rank` among all platforms of the feed |
| `service` | day and night apart (pass 2, replaces `first_last`): `{"day": {"first": "04:56", "last": "00:41", "trips": 980, "last_after_midnight": true}, "night": {"first": "00:35", "last": "05:40", "trips": 66, "routes": {"bus": ["N2", "N8", "N9"]}}}`. Clock times; `trips` are departures here; either part is absent when there is none. The night rule is the feed's own naming where the profile names it (Vilnius: route ids containing `_nightbus_`, the N1–N9 routes), else trips whose first departure falls between 00:30 and 04:30 clock time; the rule in force is written into the fact's `method` |
| `operator`, `wikidata` | OSM tags of the platform's own element |
| `nearest_stops` | up to three other stop names with distances, within 600 m |
| reserved | `direction`, `equipment` (already in the scene) |

### Street (per tile `streets` section, keyed by street key)

**Street key** (pass 2): the address register's street code where the register is the source (`rc-<GAT_KODAS>`), else name plus locality (`osm-<name>|<locality>`, the locality from `addr:city` or the profile's default). A name shared by several streets in the municipality (21 names in Vilnius, all a Vilnius street and a Grigiškės street) resolves to the street whose address points are nearest to the place asking: an OSM way, a building, a scene road. Each tile file carries `street_names: {scene road name: key}` for the named roads drawn in it, so the game finds a clicked road's facts by its name within that tile.

| Key | Value |
|---|---|
| `name` | display name (Observed; `record` is the register street code) |
| `locality` | Vilnius or Grigiškės (Derived: the register's locality code of its address points, named in the area profile) |
| `length_m` | measured along the named OSM ways in the city, a pair of parallel one-way carriageways counted once; `rank` among named streets |
| `addresses` | register address points on the street (OSM addresses in an OSM-only profile); `rank` among streets with addresses |
| `stops` | platforms whose nearest named street this is (within 40 m) |
| `routes` | `{mode: [refs]}` whose shapes run along it for at least 150 m (or half its length when shorter) |
| `districts` | district names its address points fall in |
| `wikidata` | the most common `wikidata` tag of its OSM ways |
| `named_after`, `wikipedia`, `inception` | from Wikidata through that tag |
| reserved | `surface`, `bridges` |

### Route (`routes` file, keyed by GTFS `route_id`)

| Key | Value |
|---|---|
| `ref`, `mode`, `name` | short name, `bus` or `trolleybus`, long name from the feed (Observed) |
| `length_m` | length of the most used shape, the longer direction; `rank` within its mode |
| `stops` | stops on the most used pattern |
| `ends` | `[first stop name, last stop name]` of that pattern |
| `trips` | trips on the service date; `rank` within its mode and among all routes |
| `service` | `{"day": {"first", "last", "trips", "last_after_midnight"}}` or `{"night": {"first", "last", "trips", "routes"}}`: first and last trip start, by the night rule above |
| `headway_by_hour` | `{"7": 6, "8": 6, …}` median minutes between departures from the start of the main direction, hours of the service day with at least two departures ("24" and later are after midnight, as in the feed) |
| `vehicles_out` | `{"step_min": 5, "start": "00:00", "counts": [...]}` trips in progress at each step, 313 steps to 26:00 |
| `end_to_end_min` | median running time of the main pattern |

**Reading "now" from `vehicles_out`** (for the UX session). The series counts vehicles **on the move between terminals**: a trip counts from its first departure to its last arrival, so a vehicle waiting at a terminus or in the depot is not counted ("on the move", not "on the line"). Steps are 5 minutes from 00:00 of the service day; index `i` is minute `5 i`, and the series runs to 26:00 so that trips after midnight belong to the day they started. To read "now" at city clock `hh:mm`, take `counts[floor((hh·60 + mm) / 5)]`; for a clock time after midnight that belongs to the previous service day (before about 03:00), add 24 h first. The value is exact at each step and the trips themselves are in the scene's transit file, so the game may recount at the exact minute if it wants; the series exists so a view does not have to. Per route it is in `routes`, per mode for the whole city in `city.vehicles_out`, and the peak in `city.peak_vehicles`.

### Monument (scene memorial features: `osm-node-…-memorial-0`)

`name` (from the scene), `artist` (OSM `artist_name`), `inscription` (full text; the game shortens it), `subject`, `start_date`, `operator`, `lifecycle`, `wikidata`, `kpd_ref`, and through Wikidata `inception`, `architect`, `style`, `named_after`, `wikipedia`. The pre-1800 rule for `inception` applies to buildings only.

### District and city (`city` file)

`districts.<name>`: `addresses`, `streets`, `platforms`, `buildings_registered`, with `rank` among districts. `city`: `addresses`, `streets_with_addresses`, `single_address_streets`, `most_addresses_street`, `platforms`, `stop_names`, `routes` by mode, `trips`, `busiest_platform`, `busiest_stop_name`, `vehicles_out` by mode (same series format), `peak_vehicles` by mode, `longest_route` and `shortest_route` by mode, `tallest_on_map` (`scope: "map"`), `buildings_on_map`.

### Curated kinds

`street_art` and `curiosity` are features that the scene does not have; they live in `configs/<city>-curiosities.json` with an `anchor` [lon, lat] and land in the tile that contains the anchor. Their facts use the keys `name`, `story`, `state`, `night`, `by`, `since`.

## 5. Curated files

`configs/<city>-details.json` overrides or adds facts on scene things; `configs/<city>-curiosities.json` adds features. Both ship empty in this task apart from a synthetic fixture under `tests/fixtures/`, used only by tests. No story is written until it is verified (design section 7).

```json
{
  "version": 1,
  "sources": {"go-vilnius": {"name": "Go Vilnius", "url": "https://www.govilnius.lt/", "licence": "cited fact, not copied text"}},
  "things": {
    "building-osm-way-…": {
      "anchor": [25.2875, 54.6858],
      "state": {"value": "unused", "status": "Observed", "source": "go-vilnius", "date": "2026-12-05", "reviewed": "2026-12-05"},
      "night": {"value": {"lit": true, "basis": "lighting designer's record"}, "status": "Observed", "source": "…", "reviewed": "…"},
      "story": {"value": {"text": "≤ 300 characters", "written": "2026-12-…"}, "status": "Observed", "source": ["a", "b"], "reviewed": "…"}
    }
  }
}
```

The curated value wins over every automatic value, Wikidata included; the automatic value it replaced is listed in `report.json` under `overrides`. `anchor` keeps the place of a record for a person re-keying it.

**Twin aliases** (pass 2). When the atlas build keeps one of two overlapping copies of a building under different ids (`cli/detail-seams`, `building_ownership.removed` in its `sources-*.json` receipts), the removed id is an alias of the surviving one. `./city facts` reads the receipts from `--aliases DIR` or the profile's `alias_receipts` (a directory under `--builds`, `vilnius` for the atlas build). A curated record on a removed id is re-keyed to the surviving id and listed in `report.json` under `rekeyed`; a curated id that neither resolves in the scene nor has an alias fails the build. Automatic facts need no alias: they are rebuilt with every scene.

## 6. Diff report

Each build compares itself with the bundle already in the output directory and writes `report.json.diff`: facts added, removed and changed per thing kind and key, the twenty largest changes in full, ids that disappeared, and the sources whose checksum changed. When a source changed and more than 5 % of the previous facts of one kind changed or disappeared, the build fails without replacing the bundle (`--accept-changes` lets it through and says so in the report). When no source changed, a difference comes from the code and is reported without failing. Kinds with fewer than 20 facts (the city totals, which are single values) are reported but do not trip the gate; their change shows in the district and street kinds they are counted from. A cached source without its receipt fails the build, because its origin and date could not be recorded.

## 7. Ids

Facts are keyed by the scene's feature ids: `building-osm-way-<id>`, `building-osm-relation-<id>`, `building-grpk-<cadastre uuid>`, platform ids, and street names as the scene's road features carry them. Section 9 records whether they are stable.

## 8. What a second city must supply

| Rung of the ladder | Vilnius | A city with OSM and a GTFS feed only |
|---|---|---|
| 1. The thing | scene names, premises, lifecycle tags, floors (OSM, building register) | the same from OSM; floors without a register yardstick |
| 2. Address or neighbour | address register joined in the scene, plus inheritance and "beside" | OSM addresses joined in the scene, plus inheritance and "beside" |
| 3. Street and stop | OSM streets, register address counts, GTFS | OSM streets and OSM address counts, GTFS |
| 4. District | municipal district polygons | nearest mapped `place=suburb`/`quarter`/`neighbourhood` node (Derived; boundaries are not mapped as polygons everywhere) |
| 5. City | totals from the register, OSM and the timetable | totals from OSM and the timetable, inside the configured bounds |

Wikidata (pass 2) works anywhere the OSM `wikidata` tag is mapped; it is an adapter a profile turns on (`"wikidata": {}`), read through the cache, with `--fetch wikidata` the only command that opens the network. A city whose feed names its night routes sets `night.route_id_contains`; otherwise the 00:30–04:30 window applies. A city with several localities lists their register codes under `localities`.

What it writes: a `configs/<area>-facts.json` with the scene, the city frame, the service date and its adapters (`osm`, `gtfs`; optionally an address register, a building register and district polygons, each one adapter in `harness/city_facts.py`). Nothing in the fact keys, the file layout or the checks changes. The proof on the second configured area is in the report.

## 9. Example: tile −5,5 (Architektų g., Lazdynai), written by hand

Read by hand on 2026-12-10 from `vilnius-tiles` tile `tile--5-5-3b7fcdc017475e21.json` and its properties file, the address register (`adr_gra_13.json`, stamped 2026-12-01), the building register points (stamped 2026-12-01), the district polygons and the GTFS feed for Friday 4 December 2026. Street length and route facts are left out here: they need the OSM street pass that the build performs. Four of the nine buildings are shown; the other five are apartment blocks on Architektų g. 4, 6, 8, 10 and 14 with the same keys. This example is in the version 1 shape of pass 1; version 2 (pass 2) keys the `streets` section by street key (`"rc-<code>"` instead of `"Architektų g."`), adds `key` to each building's `street` and a `street_names` map to the tile, and replaces a stop's `first_last` with `service`. The built file for this tile is the reference.

```json
{
  "version": 1,
  "tile": [-5, 5],
  "things": {
    "building-osm-way-104032563": {
      "address": {"value": "Architektų g. 2", "status": "Observed", "source": "rc-addresses", "date": "2026-12-01", "record": "157141122",
                  "method": "register point inside exactly one footprint"},
      "floors": {"value": {"floors": 5, "like": 125, "of": 321, "purpose": "Multi-apartment", "district": "Lazdynai"}, "status": "Observed",
                 "source": ["osm", "rc-buildings", "vilnius-districts"], "date": "2023-06-28",
                 "method": "storeys from OSM; yardstick: register buildings of the same purpose in the same district with the same storey count"},
      "street": {"value": {"name": "Architektų g."}, "status": "Observed", "source": "rc-addresses", "date": "2026-12-01"},
      "nearest_stop": {"value": {"name": "Riešutų st.", "stop": "5697", "distance_m": 144, "routes": {"bus": ["7", "20", "22", "62", "69", "116"]}},
                       "status": "Derived", "source": "gtfs", "date": "2026-12-04", "method": "straight line from the footprint centroid"},
      "district": {"value": {"name": "Lazdynai"}, "status": "Derived", "source": "vilnius-districts", "date": "2026-12-04",
                   "method": "footprint centroid in district polygon"}
    },
    "building-osm-way-125470046": {
      "address": {"value": "Architektų g. 10A", "status": "Observed", "source": "rc-addresses", "date": "2026-12-01",
                  "method": "register point inside exactly one footprint"},
      "outbuilding": {"value": {"reason": "area", "area_m2": 41.9}, "status": "Derived", "source": "osm", "date": "2026-12-04",
                      "method": "footprint under 60 m²"},
      "street": {"value": {"name": "Architektų g."}, "status": "Observed", "source": "rc-addresses", "date": "2026-12-01"},
      "nearest_stop": {"value": {"name": "Riešutų st.", "stop": "5697", "distance_m": 57, "routes": {"bus": ["7", "20", "22", "62", "69", "116"]}},
                       "status": "Derived", "source": "gtfs", "date": "2026-12-04", "method": "straight line from the footprint centroid"},
      "district": {"value": {"name": "Lazdynai"}, "status": "Derived", "source": "vilnius-districts", "date": "2026-12-04",
                   "method": "footprint centroid in district polygon"}
    },
    "building-osm-way-857436700": {
      "address": {"value": "Architektų g. 12", "status": "Observed", "source": "rc-addresses", "date": "2026-12-01",
                  "method": "register point inside exactly one footprint"},
      "outbuilding": {"value": {"reason": "garages"}, "status": "Observed", "source": "osm", "date": "2026-12-04"},
      "district": {"value": {"name": "Lazdynai"}, "status": "Derived", "source": "vilnius-districts", "date": "2026-12-04",
                   "method": "footprint centroid in district polygon"}
    },
    "building-osm-way-59996216": {
      "name": {"value": "Vilniaus lopšelis-darželis „Spygliukas“", "status": "Observed", "source": "osm", "date": "2026-12-04"},
      "address": {"value": "Architektų g. 16", "status": "Observed", "source": "rc-addresses", "date": "2026-12-01",
                  "method": "register point inside exactly one footprint"},
      "floors": {"value": {"floors": 2}, "status": "Observed", "source": "osm", "date": "2026-12-04"},
      "nearest_stop": {"value": {"name": "Riešutų st.", "stop": "5698", "distance_m": 112, "routes": {"bus": ["69", "116"]}},
                       "status": "Derived", "source": "gtfs", "date": "2026-12-04", "method": "straight line from the footprint centroid"},
      "district": {"value": {"name": "Lazdynai"}, "status": "Derived", "source": "vilnius-districts", "date": "2026-12-04",
                   "method": "footprint centroid in district polygon"}
    }
  },
  "streets": {
    "Architektų g.": {
      "addresses": {"value": 169, "status": "Derived", "source": "rc-addresses", "date": "2026-12-01", "method": "register points per street code"}
    }
  }
}
```

And the matching part of `city`:

```json
"districts": {"Lazdynai": {"addresses": {"value": 1235, "status": "Derived", "source": ["rc-addresses", "vilnius-districts"], "date": "2026-12-01",
                                         "method": "register point in district polygon",
                                         "rank": {"position": 12, "of": 21, "set": "districts", "by": "addresses",
                                                  "leader": {"name": "Verkiai", "value": 16679}}}}},
"city": {"addresses": {"value": 82380, "status": "Derived", "source": "rc-addresses", "date": "2026-12-01", "method": "register points in the municipality"},
         "streets_with_addresses": {"value": 2848, "status": "Derived", "source": "rc-addresses", "date": "2026-12-01", "method": "distinct street codes of register points"}}
```

Platform 5697 (Riešutų st.) has 261 departures on 4 December 2026, 305th of 1,541 platforms; the busiest is 5245 with 1,379. These go into the `stop` facts of whichever scene platform resolves to 5697.

**Format versions.** Version 1 (pass 1, 2026-12-10). Version 2 (pass 2, 2026-12-10): street keys and `street_names`, `service` instead of `first_last` on stops and on routes, `name_in_scene`, monuments as things, OSM tag keys and Wikidata keys. A reader checks `version` in `manifest.json` and in each tile file.

## 10. Where this departs from design section 5.3

1. **Streets are a per-tile section keyed by name**, not repeated inside every building. A building carries only `street.name`; the street's length, addresses and routes are written once per tile that shows the street or an address on it. A view still reads one tile file.
2. **Routes are their own file.** They belong to the network, not to a tile, and the vehicle view needs them before any tile; their size depends on the timetable, not on how many districts are built.
3. **A manifest inside the bundle.** The scene points to `manifest.json` (one checksum), which indexes content-hashed files. The design's pointer named one file; a directory of hashed files deploys without stale caches.
4. **`scope` and `rank` are fields of a fact**, so "counted on this map" and "the longest is …" do not need separate keys.
5. **Register addresses joined by containment are `Observed` with a `method`.** The value is the register's own; only inheritance and "beside" are `Derived`.
6. **No network fetch.** `--refresh` re-reads and re-verifies the cache only (task scope); fetching through `context.fetch` is the next pass.
7. **The second area's districts come from OSM place nodes**, because district polygons are a municipal adapter.
8. **The bundle is written in this checkout** (`generated/<area>-facts`), never in the shared `generated/` of the main checkout.

## Supplemental article links

For a city update with a small set of additional OSM-linked IDs, the Wikidata adapter accepts an optional `supplemental_ids` list. Existing linked IDs keep their sorted batches. Listed IDs are read individually from Wikidata EntityData, with the same cache and checksum rules. Only existing English and Lithuanian Wikipedia links are used. Institution dates, people and styles are intentionally excluded from this link-only source. Each source retains its retrieval date. The ordinary adapter still handles all fields for the other records. A listed ID absent from the scene makes no request.
