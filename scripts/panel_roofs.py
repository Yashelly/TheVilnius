# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply reviewed national orthophoto tones to matching flat roofs in the panel preview."""

import argparse
import hashlib
import json
import re
from pathlib import Path


REVIEW = Path(__file__).resolve().parents[1] / "configs" / "vilnius-panel-roofs.json"


def outline_id(geometry):
    """Treat even a new survey of the same building as a reason to check alignment again."""
    return hashlib.sha256(json.dumps(geometry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def apply_roof(feature, review):
    """Keep the original object unless this is the exact reviewed roof with no competing finish."""
    entry = review["buildings"].get(feature.get("id"))
    if not entry:
        return feature
    props = feature.get("properties") or {}
    fabric = props.get("fabric") or {}
    facts = fabric.get("facts") or {}
    finish = props.get("finish") or {}
    activity = props.get("activity") or {}
    addresses = activity.get("addresses") or []
    if (props.get("architecture_target") or fabric.get("review") or props.get("roof_plan") is not None
            or props.get("roof_shape") not in (None, "flat") or fabric.get("roof") != "flat"
            or any(key in finish for key in ("roof_color", "roof_material"))
            or any(key in fabric for key in ("roof_color", "roof_colour_reference", "roof_finish"))
            or any(key in facts for key in ("roof_color", "roof_colour", "roof_material"))):
        return feature
    if (not addresses or any(not isinstance(a, dict) or a.get("label") != entry["address"] for a in addresses)
            or entry["family"] != fabric.get("family") or fabric.get("rule") != "vilnius-" + entry["family"]
            or entry["floors"] != props.get("floors") or entry["year"] != props.get("year_built")
            or entry.get("renovated_year") != (facts.get("renovated_year") or {}).get("value")
            or any(not isinstance(v, dict) or v.get("conflict") or v.get("unread") for v in facts.values())
            or entry["outline"] != outline_id(feature.get("geometry"))):
        return feature
    color = entry.get("color")
    if not isinstance(color, str) or not re.fullmatch(r"#[a-f0-9]{6}", color):
        raise ValueError(f"Invalid sampled colour for {feature['id']}")
    painted = dict(fabric, roof_color=color, roof_colour_reference=review["source"])
    return dict(feature, properties=dict(props, fabric=painted))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Untiled output of panel_series.py")
    parser.add_argument("--output", type=Path, help="Write a separate scene. The default is a dry run.")
    args = parser.parse_args(argv)
    scene = json.loads(args.scene.read_bytes())
    review = json.loads(REVIEW.read_bytes())
    buildings = (scene.get("buildings") or {}).get("features")
    if not isinstance(buildings, list):
        parser.error("Expected an untiled scene with buildings.features")
    protected = {model["target"] for model in scene.get("architecture", [])}
    for i, building in enumerate(buildings):
        if building.get("id") in protected:
            continue
        changed = apply_roof(building, review)
        if changed is not building:
            buildings[i] = changed
            print(json.dumps({"id": building["id"], "roof_color": changed["properties"]["fabric"]["roof_color"]}))
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(scene, output, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
