# Construction sites

Status, 15 December 2026: a three-site rendering pilot on branch `claude/construction`. These are rendering rules only, kept apart from any economy or building-progression simulation.

## Inventory

The released tiles mark building footprints by `activity.condition`:
- 617 are under construction;
- 60 are abandoned;
- 194 are ruined.

These are footprints, not sites. The pilot groups the under-construction footprints into **358 sites**: footprints within 25 m of each other in EPSG:3346 form one site.
- **OSM edits:** the latest edit year is 2026 for 95 sites and 2025 for 257.
- **Orthophoto:** the ORT10LT service gives a capture date per place (layer "aerofotografavimo datos"). Every site checked was flown on 15 June 2025.

Check the current status in a dated public source before choosing a site; the orthophoto is a year and a half old.

Evidence: `docs/evidence/claude-construction-2026-12-15/site-inventory.json`.

## Recipe `construction_site`

`harness/landmark_construction.py` is a generic recipe that draws a stage on a mapped footprint:
- **`foundation`:** a slab, perimeter and interior strip footings, and rebar stubs.
- **`frame`:** slabs per level and columns on a 6 m grid. The top storey is half cast, with formwork on the rest, and a stair core rises 2 m above it.
- **`enclosed`:** rendered walls with dark, unglazed openings, a flat roof, and a debris net on scaffolding along the longest sides (`scaffold_sides`).
- **`fence`:** an anchor ring for the site hoarding. The generator builds it from the footprints buffered 3 m, minus every mapped road (half its width plus 1 m) and path (1.5 m), so roads and footpaths stay clear.
- **`crane`:** `{at, height_m, jib_m, yaw_deg}`, only where dated evidence shows a tower crane. A footprint never gets a crane automatically.

Posts, columns and rebar are faces of the shared surface, so a footprint costs 5–11 parts; a crane is 6 more. The model replaces the fabric, so unfinished floors get no lit windows at night. The far city sees a flat body at the stage's height.

Stages and heights are labelled in each entry's evidence:
- **Observed:** a stage seen on a dated orthophoto.
- **Dated public source:** for example, a listing that says the interiors are being finished.
- **Estimate:** storey counts and crane sizes without a source.
