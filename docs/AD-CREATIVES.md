# Outdoor advertising artwork and game rendering

The Vilnius catalogue covers mobility, public space, film, architecture, theatre, food and home retail. The eight artworks use original illustrated compositions, Lithuanian copy and fictional campaigns. Featured public places and activities were reviewed against first-party Vilnius sources on 2026-12-05. The retail references include an IKEA installation on Vilnius poster columns and a chocolate campaign at a central Vilnius bus shelter. The references corroborate themes and formats. Advertisement copy, logos, photography and installation artwork are authored for the game.

## Refreshing the source leads and artwork

```sh
./city ad-creatives vilnius --cache /path/to/external/city-cache --output output/ad-creative-evidence.json
./city ad-creatives vilnius --cache /path/to/external/city-cache --offline
node game/scripts/build-ad-creatives.mjs
```

[The catalogue](../configs/vilnius-ad-creatives.json) lists creative IDs, supported display kinds, the local copy, art direction and primary evidence. The discovery command accepts a different catalogue JSON path. Its optional `discovery` list names first-party case indexes, article path prefixes, local place terms and theme terms. The harness extracts matching article URLs and titles from the cached public HTML and reports leads alongside the sources already selected for the catalogue. The run on 2026-12-05 surfaced new leads on food and drink campaigns timed to Vilnius traffic and on bicycle advertising in Vilnius. Human review still determines how a lead informs an original design. The report includes a URL, SHA-256 and retrieval timestamp for each cached document. Use a fresh cache when collecting a new version of an index.

The artwork command renders three reusable PNG crops per design with the repo's browser tooling. Use `--config` to point to a different catalogue and `--output` to publish a different local asset directory. The web game uses the packaged `game/public/ad-creatives` directory. Unity can copy the same assets. Open the catalogue generation source in [build-ad-creatives.mjs](../game/scripts/build-ad-creatives.mjs).

## Placement and lighting

The renderer samples its tile's terrain. Freestanding displays on modeled paving use the street-space paving height. At pavement edges, the column uses the highest sampled support surface for the printed area and extends its solid plinth to the adjoining lower surface. Facade banners use the verified wall anchor and have shallow mounting depth. Flat creative crops are sized to the usable face, preserving the original art aspect. Poster columns wrap the surface, use their observed number of faces where available, and choose a crop from the circumference per face.

Advertising uses the existing solar clock. External fixtures give the printed face a stronger top wash. Backlit cabinets and drums light their poster evenly. Digital faces use a lower daytime baseline and brighten at dusk. Lamps with an unrecorded mode and unlit displays have no intrinsic emission. The displays use face shading with shared materials and instanced geometry. They contribute no separate pavement light, shadow-casting floodlights or per-sign light source. Public street light controls remain independent of illuminated advertising.

The default tiled game includes 281 rendered standalone placements among 337 records on 241 tiles. This includes 177 additional placements clipped to the existing detailed terrain and checked against the mapped structure footprints and bridge decks. The city atlas contains 986 renderable outdoor ads overall and supplies local street views beyond detailed areas. Those undetailed street views retain the atlas's existing flat terrain. Existing shelter ad faces reuse local artwork when assigned by the harness. Their records remain in the advertising inventory without duplicating shelter geometry.

## Preview

```sh
./city build pilot --offline --tiles
npm --prefix game run build
./city preview pilot
```

The preview accepts `view=stulginskio-ad-banner`, `view=kalvariju-ad-billboard` and `view=gostauto-ad-panel`. Use `time=12:00` and `time=22:00` to compare day and night. Select a display to inspect its size, mounting, and source evidence. The browser check in [check-advertising.mjs](../game/scripts/check-advertising.mjs) records matching viewpoints, texture and lighting readback, and any unexpected network traffic.

The browser review exercised the mounted banner, billboard, cabinet and column in the central area, an unlit column in the west area, and a lit billboard in the atlas street view at Šiltnamių Street outside the detailed areas. It also checked the mounted banner and a newly included unlit billboard in the canonical tiled game. Daytime tiled captures at these sites show a separate rendering limitation in nearby ordinary buildings, where some façade and roof materials appear almost black. The central district's version 1 preview displays those building materials.
