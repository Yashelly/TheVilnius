# Terrain continuity audit

Run `./city export-tiles vilnius --out generated/vilnius-tiles` and `./city base vilnius --offline`, then
`.venv/bin/python -m harness.terrain_audit generated/vilnius-tiles --output /private/tmp/terrain-audit.json`.
The offline audit samples every adjacent tile boundary at 20 m, and the exposed perimeter of the union of
detailed source coverage and actual tile ground against the base mesh. It also screens the shared city
lattice for adjacent elevations more than 10 m apart. A flagged slope can be real: compare it to source data
before changing it. The tile/base comparison is before the viewer's terrain transition and is not a measured
visible crack. Local height patches are included in tile-boundary samples but not the lattice-jump screen.
The result depends on the built scene and source snapshot, and does not replace gameplay-camera inspection.
The audit exits nonzero if a sampled tile boundary differs by more than 1 cm. Merged exports also reject
such differences before publishing the manifest, with samples no more than 2 m apart and local height patches
included. The gate does not run on a single-scene V1 export, and it does not reject steep slopes or raw
base-to-detail differences. Sampling cannot rule out a narrower unsampled defect.

On December 6, 2026 the city contained 250 tiles and 323 adjacent pairs. Before seam correction 8,398
boundary samples had no tile-to-tile gap over 1 cm, but 23 edges of the shared 9.6 m lattice rose or fell
more than 10 m. At a Lazdynai source priority boundary, adjoining source grids differed by about 20 m.
The city configuration now prioritizes municipal lidar over the coarser Skadi mosaic. At a source boundary,
the lower-priority source receives a smooth local correction toward the higher-priority source over 120 m;
an explicitly configured seam width takes precedence. An earlier source within the same priority class keeps
its original heights. Equal adjoining heights and shared steep slopes are retained without flattening.

The first post-change export still contained 250 tiles and 323 adjacent pairs, with no tile seam over 1 cm
in 8,398 samples. The count of lattice jumps over 10 m fell from 23 to 1, and the largest from 18.782 m
to 10.071 m. The remaining flag lies inside the west municipal lidar source near
25.2096319, 54.6784904; the first lattice height agrees with that source, so it was not automatically
flattened. These are screening statistics, not an independent survey of accuracy. Source vertical datums,
municipal redistribution terms, and the continuity of features not captured by the DEM remain unverified.

The runtime edge-height transition can be checked separately with
`.venv/bin/python -m harness.terrain_edge_audit generated/vilnius-tiles --output output/playwright/district-terrain-review/terrain-edge-audit.json`. The audit samples exposed edges of
the union of the actual `tile_ground` rectangles at no more than 20 m intervals, evaluates the original
survey-coverage red channel and the new tile-boundary red channel with the same linear mask sampling as
CPU and GPU, and compares each blended height to the triangle-split L0 surface. It includes a local
height patch when the sampled point lies inside one. The reproducible comparison is an offline model of
the shaders, not a framebuffer or unsampled-edge proof. The command exits nonzero when the post-transition
maximum exceeds the intentional offset by more than 1 cm.

For the December 6 bundle, 9,204 exposed-edge samples gave a maximum absolute offset of 3.809 m before
the tile-boundary transition and 0.030 m after; the 95th percentile changed from 0.162 m to 0.030 m.
The remaining 0.030 m is the viewer's intentional height offset above the base: at zero red weight the
detailed fragment is discarded, leaving the base visible. The same offset is used by CPU height queries.
An exact geometric intersection of the exposed union boundary with the portions of both local height-patch
rectangles present in their owning tiles returned no intersections; zero edge samples fell inside a patch.
The patch conclusion is specific to this bundle and must be repeated after changing coverage or patches.
The green colour-feather channel is independent and is not changed by the tile-height transition.

After the refreshed districts and base rebuild on December 7, the same audit passed with 250 tiles,
323 adjacent pairs and 8,398 seam samples (maximum numerical discrepancy 2.19e-10 m). At 6,810 sampled
coverage/base perimeter points, the absolute raw height difference had median 0.801 m, 95th percentile
3.593 m and maximum 17.888 m; 158 samples exceeded 5 m. These values precede the viewer transition and
are not measurements of visible holes. The separate runtime transition check does not independently cover
the local Gediminas height patch. The machine-readable report is
`output/playwright/district-terrain-review/terrain-audit.json`.

## Production-preserving ground update, December 7

The published V3 snapshot contained 121 details and 289 tiles; rebuilding an older local atlas with 109 details would remove western districts and was rejected. The complete 121-detail offline build was exported as a ground donor. The release keeps the published V3 as the authority for all other layers, transfers the donor's terrain, local height/normal patches, land-cover render features, corresponding land-cover properties and district land-cover metrics, rebuilds the base, and applies the separately checked Upper Castle patch.

For the reviewed snapshots, SHA-256 values were: published archive `87dbb3ed7afb98a3e466f5350dabf4bc31cb4c542d0ebe7886a1820dab0f4d6a`, published `scene.json` `b1e148496f417cb46f0a1b4bd166313ab63802a8f815a96f33160c1e8e6361b7`, rebuilt ground donor `scene.json` `3bf9967515905443dcbd390315508304b3c92d2686a56c706833179383d693e5`, and integrated release `scene.json` `354b5e834fb641ed3d326f14d99056ebb4dbc35424357f8c6471a5d33e567dcf`. These identify this specific review, not future builds.

The complete donor has 32,283 land-cover IDs: 32,122 also existed in the published snapshot, 161 are new and 44 old IDs are absent. The exact added and excluded IDs and every donor detail hash are stored in the release manifest's `land_cover_rebase` record. An independent geometric comparison found that donor polygons cover the 44 removed IDs' footprints to within 0.1 m² in total; some land-cover classes changed, so this is not a claim that the materials are identical. In all 289 tiles, non-ground render data and non-land-cover properties match the published snapshot after excluding the Upper Castle whitelist below. All terrain fields match the full donor. Traffic and transit retain the published payloads.

The Upper Castle exception is limited to tiles `(4,2)` and `(4,3)`: architecture targets `building-grpk-5f630807-1418-432b-a2dd-06f2c399b242`, `building-grpk-bf588f3a-73ae-42d6-9885-73566e27ca83`, `building-grpk-e3b4e6be-d7f3-48fd-bf84-43229e58302e`; building fabric for the latter two; `plazaPavingSpans` for `osm-way-119430042-path-0`, `osm-way-146482546-path-0` and `osm-way-1484288530-path-0`; courtyard parcel `estimated-upper-castle-courtyard` and its `-hole-0` / `-hole-1`; and the `gediminas-hill` street view and its attribution. The patch checks a whitelist and preserves the earlier road continuations.

To repeat with the same cached snapshots, in a clean release checkout with the production revision and required source receipts available, set `WORK` to an external staging directory and run:

```sh
mkdir -p "$WORK"
git show 079e5f1:deploy/vilnius-tiles.zip > "$WORK/published.zip"
python3 -m zipfile -e "$WORK/published.zip" "$WORK/published"
./city build vilnius --offline --output "$WORK/build"
./city export-tiles "$WORK/build/vilnius" --out "$WORK/build/vilnius-tiles"
.venv/bin/python -m harness.ground_rebase --origin "$WORK/published" --origin-archive "$WORK/published.zip" --donor "$WORK/build/vilnius-tiles" --out "$WORK/ground"
./city base vilnius --bundle "$WORK/ground" --offline
python3 scripts/patch-vilnius-summit.py "$WORK/ground" "$WORK/build/vilnius-tiles" "$WORK/integrated"
python3 deploy/pack_scene.py "$WORK/integrated" "$WORK/release.zip"
```

The ground transfer is staging-only: it rejects mismatched tile grids or district order, records both manifest hashes and the published archive hash, and requires a subsequent base rebuild. Re-run the terrain, exposed-edge, archive, non-ground comparison and browser checks before publishing. The reviewed integrated terrain had 289 tiles, 423 adjacent pairs and no sampled tile seam over 1 cm. Its exposed-edge audit sampled 8,060 points: the modelled post-transition maximum and p95 were 0.03 m. No sample crossed the local height patch, which remains a separate limitation.
