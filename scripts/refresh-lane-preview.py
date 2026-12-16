"""Refresh lanes and crossing rules in a local copy with the same timetable and road tiles."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deploy.traffic_overlay import digest, verify


def refresh(bundle, report_dir, config):
    manifest = bundle / "scene.json"
    scene = json.loads(manifest.read_bytes())
    report = json.loads((report_dir / "transit-lanes-report.json").read_bytes())
    if report["problems"] != 0:
        raise ValueError("Transit lanes did not pass the timetable gate")
    entry = report["scene_entry"]["transitJunctions"]
    name = f"transit-lanes-{entry['sha256'][:16]}.json"
    if entry["file"] != name or Path(name).name != name or digest((report_dir / name).read_bytes()) != entry["sha256"]:
        raise ValueError("Invalid lane sequence file")
    scene["transitJunctions"] = entry
    if not (bundle / name).exists():
        shutil.copyfile(report_dir / name, bundle / name)
    verify(bundle, scene)
    rules = scene["liveTransit"]["crossings"]
    if rules["inputs"]["liveTransit"] != scene["liveTransit"]["sha256"]:
        raise ValueError("Existing terminal rules refer to a different timetable")
    baked = json.loads(subprocess.check_output([
        "node", ROOT / "game/scripts/derive-transit-crossings.mjs",
        bundle / scene["liveTransit"]["file"], bundle / scene["trafficNetwork"]["file"], config,
    ]))
    rules.update(baked)
    for key in ("trafficNetwork", "liveTransit"):
        if rules["inputs"][key] != scene[key]["sha256"]:
            raise ValueError(f"Stale {key} crossing rules")
    with NamedTemporaryFile("w", dir=bundle, delete=False) as pending:
        json.dump(scene, pending, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    Path(pending.name).replace(manifest)
    print(f"Checked {report['shapes']} paths and {len(rules['crossingYields'])} crossing pairs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("report_dir", type=Path)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/vilnius-transit-crossings.json")
    args = parser.parse_args()
    refresh(args.bundle, args.report_dir, args.config)
