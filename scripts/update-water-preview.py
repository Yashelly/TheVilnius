"""Apply a configured atlas water surface to a local review manifest."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from shapely.geometry import mapping, shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.hydrography import join_surface


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Existing tiled scene.json")
    parser.add_argument("config", type=Path, help="District configuration declaring atlas_join.water_surface")
    parser.add_argument("output", type=Path, help="Path for the resulting local review manifest")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    config = json.loads(args.config.read_text())
    model = config.get("atlas_join", {}).get("water_surface")
    if manifest.get("version") != 3 or not manifest.get("hydrography") or not model:
        parser.error("Expected a tiled atlas manifest with hydrography and a configured atlas water surface")

    water = join_surface(manifest["hydrography"], model)
    surfaces = [f for f in water["features"] if f["properties"]["hydroId"] == model["id"]]
    if not surfaces:
        parser.error("The configured water surface did not match the manifest")
    # Stable rings make repeated review updates byte-identical.
    for feature in surfaces:
        feature["geometry"] = mapping(shape(feature["geometry"]).normalize())
    manifest["hydrography"] = water
    metadata = manifest.get("layers", {}).get("global", {}).get("hydrography")
    if metadata is not None:
        metadata["bytes"] = len(encoded(water).encode("utf-8"))

    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False) as pending:
        temporary = Path(pending.name)
        try:
            pending.write(encoded(manifest))
            pending.close()
            temporary.replace(args.output)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"Updated {len(surfaces)} surface polygon(s) for {model['name']} in {args.output}")


if __name__ == "__main__":
    main()
