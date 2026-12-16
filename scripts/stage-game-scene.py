"""Stage reproducible game inputs in a new directory, without modifying a source bundle.

Usage: python scripts/stage-game-scene.py <bundle root> <new directory> <city>
Run the original facts and carriageway checks first. Run facts --check again on this copy.
Keep timing logs, stage registry paths and build reports with the source, outside game assets.
"""
import argparse
import gzip
import hashlib
import json
import shutil
from pathlib import Path


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verified(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError(f"Stale scene metadata: {path.name}")
    return json.loads(raw)


def stage(source, target, city):
    if not city or Path(city).name != city or target.resolve().is_relative_to(source.resolve()):
        raise ValueError("Choose a city identifier and a fresh destination outside the source bundle")
    tiles, facts, massing = (f"{city}-{suffix}" for suffix in ("tiles", "facts", "massing"))
    scene = json.loads((source / tiles / "scene.json").read_bytes())
    pointer = scene.pop("facts")
    manifest = verified(source / facts / "manifest.json", pointer["sha256"])
    sources = verified(source / facts / "sources.json", manifest["sources"]["sha256"])
    original = digest(encoded(scene))
    if original != manifest["scene"]["sha256"] or original != sources["scene"]["sha256"]:
        raise ValueError("The facts were built for a different scene")
    reference = json.loads((source / massing / "massing.json").read_bytes())
    if reference["file"] != f"massing-{reference['sha256'][:16]}.json":
        raise ValueError("Unexpected massing index filename")
    index = verified(source / massing / reference["file"], reference["sha256"])
    if index["ground"]["base"] != scene["base"]["file"]:
        raise ValueError("Massing and scene have different ground")

    # Preserve geometry budgets, counts and all source observations. The raw times
    # depend on host load, including the per-leaf worker measurement.
    geometry = scene["metrics"]["tile_geometry"]
    geometry.pop("seconds", None)
    for leaf in geometry["leaves"].values():
        leaf.pop("ms", None)
    # Each global layer records its compact JSON length without the file's final newline.
    summary = scene.get("layers", {}).get("global", {}).get("metrics")
    if summary is not None:
        summary["bytes"] = len(encoded(scene["metrics"])) - 1
    manifest["scene"]["sha256"] = sources["scene"]["sha256"] = digest(encoded(scene))
    raw = encoded(sources)
    manifest["sources"].update(sha256=digest(raw), bytes=len(raw), gzip_bytes=len(gzip.compress(raw, mtime=0)))
    scene["facts"] = dict(pointer, sha256=digest(encoded(manifest)))
    index["ground"]["bundle"] = f"generated/{tiles}"
    sha = digest(encoded(index))
    target.mkdir(parents=True, exist_ok=False)
    for name, exclude in [(tiles, ["scene.json"]), (facts, ["report.json", "sources.json", "manifest.json"]),
                          (massing, ["report.json", "stages.json", "massing.json", reference["file"]])]:
        shutil.copytree(source / name, target / name, ignore=shutil.ignore_patterns(*exclude))
    (target / tiles / "scene.json").write_bytes(encoded(scene))
    (target / facts / "sources.json").write_bytes(raw)
    (target / facts / "manifest.json").write_bytes(encoded(manifest))
    name = f"massing-{sha[:16]}.json"
    (target / massing / name).write_bytes(encoded(index))
    (target / massing / "massing.json").write_bytes(encoded(dict(reference, sha256=sha, file=name)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("city")
    args = parser.parse_args()
    stage(args.source, args.target, args.city)
