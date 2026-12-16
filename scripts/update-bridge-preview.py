"""Use reviewed bridge and street centerlines in a local atlas review manifest and its changed leaves."""

import argparse
import json
import sys
from pathlib import Path

from shapely.geometry import box, shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.context import BuildContext, DEFAULT_CACHE, write_json
from harness.geography_osm import build_vectors
from harness.scene_tiles import store


def load(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Local tiled atlas manifest")
    parser.add_argument("config", type=Path, help="District configuration declaring atlas_join.replace_geography")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("output", type=Path, help="Path for the new manifest and directory for changed leaf files")
    parser.add_argument("--tiles-root", type=Path, help="Directory holding input leaves, if separate from the manifest")
    args = parser.parse_args()
    manifest = load(args.manifest)
    context = BuildContext(load(args.config), args.cache, offline=True)
    ids = set(context.config.get("atlas_join", {}).get("replace_geography", []))
    geography, _ = build_vectors(context)
    references = {
        f["id"]: f for f in geography["features"]
        if f["id"] in ids and f["properties"]["kind"] in {"bridge", "road"}
        and f["geometry"]["type"] == "LineString"
    }
    if manifest.get("version") != 3 or not ids or references.keys() != ids:
        parser.error("Expected an atlas manifest and a road or bridge centerline for every configured replacement")
    bounds = {id: box(*shape(f["geometry"]).bounds) for id, f in references.items()}
    updated = set()
    changed = []
    root = args.tiles_root or args.manifest.parent

    def read_atlas_file(name):
        local = args.manifest.parent / name
        return load(local if local.is_file() else root / name)

    for entry in manifest["tiles"]:
        extent = box(*(entry.get("content_bounds") or entry["bbox"]))
        if not any(extent.intersects(b) for b in bounds.values()):
            continue
        tile = read_atlas_file(entry["file"])
        matched = set()
        for feature in tile["geography"]:
            if (review := references.get(feature["id"])) is None:
                continue
            if not extent.covers(bounds[feature["id"]]):
                parser.error(f"The restored bridge exceeds the existing tile content bounds: {feature['id']}")
            inspection = read_atlas_file(entry["props"])["geography"].get(feature["id"], {})
            if inspection.get("properties", {}).get("sourceTimestamp") != review["properties"].get("sourceTimestamp"):
                parser.error(f"The reviewed source revision differs for {feature['id']}")
            feature["geometry"] = review["geometry"]
            matched.add(feature["id"])
        if matched:
            changed.append((entry, tile))
            updated.update(matched)

    if updated != ids:
        parser.error(f"Missing atlas centerlines: {', '.join(sorted(ids - updated))}")
    for entry, tile in changed:
        prefix = f"tile-{entry['column']}-{entry['row']}"
        name, size, compressed, _ = store(args.output.parent, prefix, tile)
        entry.update(file=name, bytes=size, gzip_bytes=compressed)
    write_json(args.output, manifest)
    print(f"Restored {len(updated)} road or bridge centerline(s) in {len(changed)} leaf file(s) for {args.output}")


if __name__ == "__main__":
    main()
