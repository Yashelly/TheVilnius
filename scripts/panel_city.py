# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate Vilnius apartment details on full district records, before tiling."""

import argparse
from collections import Counter
import json
from pathlib import Path

if __package__:
    from .apartment_approaches import approach_layouts, entrance_field
    from .entrance_source import read_entrances, read_walk_obstacles
    from .entrance_walks import add_entrance_walks
    from .panel_entrances import access_index, apply_entrances
    from .panel_equipment import apply_equipment
    from .panel_roofs import FIXTURES, REVIEW, apply_roof, survey_entry, validate_survey
    from .panel_series import apply_series, review
else:
    from apartment_approaches import approach_layouts, entrance_field
    from entrance_source import read_entrances, read_walk_obstacles
    from entrance_walks import add_entrance_walks
    from panel_entrances import access_index, apply_entrances
    from panel_equipment import apply_equipment
    from panel_roofs import FIXTURES, REVIEW, apply_roof, survey_entry, validate_survey
    from panel_series import apply_series, review


def require_panel_engine():
    """Fail before a build if the linked engine predates these materials."""
    try:
        from harness.city_classify import WALL_PALETTES
        from harness.ordinary_defaults import estimated_height
    except ImportError as exc:
        raise ValueError("Panel details require the paired Tyaicoon engine on PYTHONPATH") from exc
    families = ("panel-balcony", "panel-loggia", "panel-relief", "panel-renovated", "panel-tower")
    if not callable(estimated_height) or not all(WALL_PALETTES.get(key) for key in families):
        raise ValueError("Panel details require all five Tyaicoon panel palettes")


# Cool felt tones and muted metal or painted entrance surrounds. Keep these
# estimates separate from the dated, address-specific colour review.
_FELT = ("#797e84", "#82868b", "#898c91", "#919397")
_SURROUNDS = ("#69665b", "#6c706c", "#786e60", "#5e6567")


def _tones(feature):
    from harness.city_classify import seed_for

    props = feature["properties"]
    fabric = props["fabric"]
    facts = fabric["facts"]
    estimates = {}
    if "roof_fixture_method" in fabric and "roof_color" not in fabric:
        estimates["roof_color"] = _FELT[seed_for(feature["id"]) % len(_FELT)]
    if ("colour_reference" not in fabric and "renovation_project" not in fabric
            and "entrance_color" not in fabric and "entrance_color" not in facts
            and not (props.get("finish") or {}).get("wall_color")):
        # A street shares its trim. The building ID would split a joined row.
        labels = {a["label"].rsplit(" ", 1)[0] for a in props["activity"].get("addresses") or []
                  if isinstance(a, dict) and isinstance(a.get("label"), str)}
        key = next(iter(labels)) if len(labels) == 1 else fabric["family"]
        estimates["entrance_color"] = _SURROUNDS[seed_for(key) % len(_SURROUNDS)]
    if not estimates:
        return feature
    updated = dict(fabric, **estimates, synthetic_colours=sorted(estimates))
    return dict(feature, properties=dict(props, fabric=updated))


def _panel_wall(feature):
    fabric = (feature.get("properties") or {}).get("fabric") or {}
    facts = fabric.get("facts")
    return isinstance(facts, dict) and isinstance(facts.get("wall"), dict) and facts["wall"].get("value") == "panel"


def panel_ids(scene):
    """Collect candidate ways across districts before scanning the atlas extract once."""
    return {f["id"] for f in scene["buildings"]["features"]
            if _panel_wall(f) or entrance_field(f)}


def _count_entrances(totals, fabric):
    basis = fabric["entrance_basis"]
    totals["entrance_buildings"] += 1
    totals["mapped_entrances"] += sum(label.startswith("Mapped") for label in basis)
    totals["estimated_entrances"] += sum(label.startswith("Estimated") for label in basis)


def entrance_inputs(path, building_ids):
    """Scan once per atlas. Reuse the obstacle index across all owner districts."""
    entrances = read_entrances(path, building_ids, verified_only=True)
    options = dict(entrances=entrances)
    if entrances:
        options["walk_obstacles"] = read_walk_obstacles(path)
    return options


def generate_panels(scene, *, origin_lat=None, survey=None, entrances=None, walk_obstacles=None):
    """Update an untiled scene after ownership resolution. Keep input survey facts intact."""
    buildings = (scene.get("buildings") or {}).get("features")
    if not isinstance(buildings, list):
        raise ValueError("Expected an untiled scene with buildings.features")
    require_panel_engine()
    if origin_lat is None:
        if scene.get("origin"):
            origin_lat = scene["origin"][1]
        elif scene.get("bbox"):
            origin_lat = (scene["bbox"][1] + scene["bbox"][3]) / 2
        else:
            origin_lat = 54.7
    if survey is not None:
        validate_survey(survey)
        if abs(survey["origin_lat"] - origin_lat) > 1e-8:
            raise ValueError("Roof survey and scene use different origin latitudes")
    protected = {model["target"] for model in scene.get("architecture", [])}
    roofs = json.loads(REVIEW.read_bytes())
    layouts = json.loads(FIXTURES.read_bytes())
    totals = Counter(matched=0)
    streets = (scene.get("geography") or {}).get("features") or []
    access = access_index(streets) if entrances else None
    for i, original in enumerate(buildings):
        if original.get("id") in protected:
            continue
        if not _panel_wall(original):
            continue
        candidate, match = review(original, register_storeys=True)
        if not match:
            continue
        updated = apply_series(candidate, match)
        reviewed = apply_roof(updated, roofs, layouts)
        # A changed survey invalidates the alignment of the whole review.
        # Do not silently substitute synthetic equipment on a reviewed address.
        manual = original["id"] in roofs["buildings"]
        measurement = None
        if not manual:
            measurement = survey_entry(updated, survey) if survey is not None else None
            reviewed = apply_equipment(reviewed, origin_lat=origin_lat, measurement=measurement)
        buildings[i] = _tones(reviewed)
        if entrances is not None and original["id"] in entrances:
            placed = apply_entrances(buildings[i], entrances[original["id"]], origin_lat=origin_lat, access=access)
            if placed is not buildings[i]:
                _count_entrances(totals, placed["properties"]["fabric"])
                buildings[i] = placed
        result = buildings[i]["properties"]["fabric"]
        totals["matched"] += 1
        totals[result["family"]] += 1
        totals["register_storeys"] += int(candidate is not original)
        totals["photo_facades"] += int("colour_reference" in result)
        totals["reviewed_roofs"] += int(manual and "roof_colour_reference" in result)
        totals["reviewed_layouts"] += int(manual and "roof_fixture_reference" in result)
        if measurement:
            totals["survey_roofs"] += int("roof_colour_reference" in result)
            totals["survey_layouts"] += int("roof_fixture_reference" in result)
        totals["generated_layouts"] += int("roof_fixture_method" in result)
        totals["units"] += len(result.get("roof_fixtures", []))
        if result.get("roof_muted_lids"):
            totals["muted_lids"] += len(result["roof_muted_lids"])
        if result.get("roof_housings"):
            totals["housing_roofs"] += 1
            totals["housings"] += len(result["roof_housings"])
        totals["caps"] += len(result.get("roof_caps", []))

    if entrances:
        for i, updated in approach_layouts(scene, entrances, origin_lat, access):
            fabric = updated["properties"]["fabric"]
            if "apartment_entrances" in fabric:
                totals["ordinary_entrance_buildings"] += 1
            if fabric["entrance_basis"][0].startswith("Estimated from lawn gaps"):
                totals["approach_buildings"] += 1
            _count_entrances(totals, fabric)
            buildings[i] = updated
        if access:
            walks = add_entrance_walks(scene, entrances, origin_lat, walk_obstacles)
            if walks:
                totals["estimated_entrance_walks"] = walks

    metrics = (scene.get("metrics") or {}).get("buildings")
    if totals["matched"] and isinstance(metrics, dict):
        fabrics = [b["properties"]["fabric"] for b in buildings if b["properties"].get("fabric")]
        for name, field in (("families", "family"), ("rules", "rule"), ("evidence", "evidence"), ("basis", "basis")):
            key = "fabric_" + name
            if key in metrics:
                counts = Counter(f[field] for f in fabrics if f.get(field))
                metrics[key] = dict(sorted(counts.items()))
    return dict(totals)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Full untiled scene with register facts")
    parser.add_argument("--roof-survey", type=Path, help="Optional offline ORT10LT measurements")
    parser.add_argument("--entrance-osm", type=Path, help="Local OSM extract for entrance placement")
    parser.add_argument("--output", type=Path, help="Write a new scene file. Omit for a coverage report only.")
    args = parser.parse_args(argv)
    scene = json.loads(args.scene.read_bytes())
    try:
        survey = json.loads(args.roof_survey.read_bytes()) if args.roof_survey else None
        options = entrance_inputs(args.entrance_osm, panel_ids(scene)) if args.entrance_osm else {}
        report = generate_panels(scene, survey=survey, **options)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(scene, output, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
