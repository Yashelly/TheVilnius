# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply reviewed flat roof colours and optional equipment footprints in the panel preview."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

if __package__:
    from .roof_source import CREDIT, LICENCE, SERVICE, SOURCE
else:
    from roof_source import CREDIT, LICENCE, SERVICE, SOURCE


REVIEW = Path(__file__).resolve().parents[1] / "configs" / "vilnius-panel-roofs.json"
FIXTURES = REVIEW.with_name("vilnius-panel-roof-fixtures.json")


def outline_id(geometry):
    """Treat even a new survey of the same building as a reason to check alignment again."""
    return hashlib.sha256(json.dumps(geometry, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fixture_rows(rows):
    """Check the wire format here. The renderer also checks the actual roof polygon."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 48:
        return False
    for row in rows:
        if (not isinstance(row, list) or len(row) != 5
                or not all(type(v) in (float, int) and math.isfinite(v) for v in row)
                or not 0.4 <= row[3] <= row[2] <= 5):
            return False
    return True


def housing_rows(rows):
    """Validate the compact wire format for larger roof housings."""
    return (isinstance(rows, list) and 1 <= len(rows) <= 8
            and all(isinstance(row, list) and len(row) == 5
                    and all(type(v) in (float, int) and math.isfinite(v) for v in row)
                    and 4 <= row[2] <= 12 and 2 <= row[3] <= min(5, row[2])
                    and abs(row[4]) <= 180 for row in rows))


def _lid_indices(indices, rows):
    return (isinstance(indices, list) and 0 < len(indices) <= len(rows)
            and all(type(i) is int and 0 <= i < len(rows) for i in indices)
            and all(a < b for a, b in zip(indices, indices[1:])))


def add_layout(result, layout, source, building_id):
    """Only add a second pass of detail to the exact layout reviewed with the photo."""
    if "roof_fixtures" not in result and "roof_fixture_reference" not in result:
        if not fixture_rows(layout.get("fixtures")):
            raise ValueError(f"Invalid rooftop footprints for {building_id}")
        result.update(roof_fixtures=layout["fixtures"], roof_fixture_reference=source)
    if ("caps" not in layout or "roof_caps" in result or "roof_cap_reference" in result
            or result.get("roof_fixtures") != layout["fixtures"] or result.get("roof_fixture_reference") != source):
        return
    caps, reference = layout["caps"], layout.get("cap_reference")
    if (not isinstance(caps, list) or not 1 <= len(caps) <= 8
            or any(not isinstance(row, list) or len(row) != 3
                   or not all(type(v) in (float, int) and math.isfinite(v) for v in row)
                   or not 0.4 <= row[2] <= 1 for row in caps)
            or not isinstance(reference, dict) or not reference.get("name")
            or not str(reference.get("url", "")).startswith("https://")):
        raise ValueError(f"Invalid round caps or missing photo reference for {building_id}")
    result.update(roof_caps=caps, roof_cap_reference=reference)


def apply_roof(feature, review, fixtures=None):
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
    painted = ("roof_color" in fabric or "roof_colour_reference" in fabric)
    if painted and (not fixtures or fabric.get("roof_color") != entry["color"]
                    or fabric.get("roof_colour_reference") != review["source"]):
        return feature
    if (props.get("architecture_target") or fabric.get("review") or props.get("roof_plan") is not None
            or props.get("roof_shape") not in (None, "flat") or fabric.get("roof") != "flat"
            or any(key in finish for key in ("roof_color", "roof_material"))
            or "roof_finish" in fabric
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
    result = dict(fabric, roof_color=color, roof_colour_reference=review["source"])
    layout = fixtures["buildings"].get(feature["id"]) if fixtures else None
    if (layout and all(layout[k] == entry[k] for k in ("outline", "address", "offset_px"))
            and fixtures["exports"].get(entry["area"]) == review["areas"][entry["area"]]["sha256"]):
        add_layout(result, layout, fixtures["source"], feature["id"])
    if result == fabric:
        return feature
    return dict(feature, properties=dict(props, fabric=result))


def validate_survey(survey):
    """Reject malformed or unrelated inputs before processing an atlas."""
    header = dict(schema=1, source=SOURCE, credit=CREDIT, licence=LICENCE, service=SERVICE)
    if (not isinstance(survey, dict) or any(survey.get(k) != v for k, v in header.items())
            or type(survey.get("origin_lat")) not in (int, float) or not -90 < survey["origin_lat"] < 90
            or not isinstance(survey.get("buildings"), dict) or not isinstance(survey.get("exports"), dict)):
        raise ValueError("Expected an ORT10LT roof survey with building records and export receipts")
    for key, entry in survey["buildings"].items():
        if not isinstance(entry, dict) or entry.get("status") not in ("accepted", "missing", "rejected"):
            raise ValueError(f"Unknown roof survey status for {key}")
        if entry["status"] != "accepted":
            continue
        area = entry.get("area")
        meta = survey["exports"].get(area) if isinstance(area, str) else None
        if (not isinstance(meta, dict) or meta.get("service") != SERVICE
                or not re.fullmatch(r"[a-f0-9]{64}", str(meta.get("sha256")))
                or not re.fullmatch(r"[a-f0-9]{64}", str(entry.get("outline")))
                or not re.fullmatch(r"#[a-f0-9]{6}", str(entry.get("color")))
                or (entry.get("fixtures") != [] and not fixture_rows(entry.get("fixtures")))
                or ("muted_lids" in entry and not _lid_indices(entry["muted_lids"], entry["fixtures"]))
                or (entry.get("housings", []) != [] and not housing_rows(entry["housings"]))):
            raise ValueError(f"Invalid roof survey data for {key}")


def survey_entry(feature, survey):
    """A changed building invalidates its measurement, including a change in roof height."""
    entry = survey["buildings"].get(feature["id"])
    props = feature["properties"]
    if (not entry or entry["status"] != "accepted" or entry.get("floors") != props.get("floors")
            or entry.get("year") != props.get("year_built") or entry.get("height_m") != props.get("height_m")
            or entry["outline"] != outline_id(feature["geometry"])):
        return None
    meta = survey["exports"][entry["area"]]
    reference = dict(name=CREDIT + " · automatically estimated from aerial imagery", url=SOURCE,
                     licence=LICENCE, sha256=meta["sha256"])
    return entry, reference


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Untiled output of panel_series.py")
    parser.add_argument("--fixtures", action="store_true", help="Include reviewed rooftop footprints and caps")
    parser.add_argument("--output", type=Path, help="Write a separate scene. The default is a dry run.")
    args = parser.parse_args(argv)
    scene = json.loads(args.scene.read_bytes())
    review = json.loads(REVIEW.read_bytes())
    fixtures = json.loads(FIXTURES.read_bytes()) if args.fixtures else None
    buildings = (scene.get("buildings") or {}).get("features")
    if not isinstance(buildings, list):
        parser.error("Expected an untiled scene with buildings.features")
    protected = {model["target"] for model in scene.get("architecture", [])}
    for i, building in enumerate(buildings):
        if building.get("id") in protected:
            continue
        changed = apply_roof(building, review, fixtures)
        if changed is not building:
            buildings[i] = changed
            fabric = changed["properties"]["fabric"]
            report = {"id": building["id"], "roof_color": fabric["roof_color"]}
            if fixtures:
                original = building["properties"]["fabric"]
                for field in ("fixtures", "caps"):
                    key = "roof_" + field
                    report[field + "_added"] = 0 if key in original else len(fabric.get(key, []))
            print(json.dumps(report))
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(scene, output, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
