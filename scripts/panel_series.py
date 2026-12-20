# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate a facade family for documented Vilnius panel estates before tiling a scene."""

import argparse
import json
from math import dist
from pathlib import Path

from pyproj import Transformer
from shapely import transform
from shapely.errors import GEOSException
from shapely.geometry import shape


_METRIC = Transformer.from_crs(4326, 3346, always_xy=True)

# Study windows and street corridors give one supporting point. Several streets cross
# estates, so a name alone does not establish a location or rule out a design.
_EARLY = (
    ("Žirmūnai", (25.284, 54.699, 25.311, 54.726), {"Apkasų", "Minties", "Žirmūnų"}),
)
_LOGGIA = (
    ("Lazdynai", (25.191, 54.662, 25.225, 54.686), {"Architektų", "Erfurto", "Žėručio"}),
    ("Karoliniškės", (25.193, 54.684, 25.229, 54.703),
     {"Loretos Asanavičiūtės", "Algimanto Petro Kavoliuko", "Sausio 13-osios", "Rolando Jankausko", "Vytauto Vaitkaus"}),
    ("Viršuliškės", (25.210, 54.702, 25.236, 54.714), {"Viršuliškių", "Justiniškių", "Tujų", "Šešuolių"}),
    ("Baltupiai", (25.260, 54.724, 25.281, 54.737), {"Baltupio", "Didlaukio"}),
)
_RELIEF = (
    ("Šeškinė", (25.231, 54.706, 25.258, 54.723), {"Šeškinės", "Musninkų", "Ukmergės", "Čiobiškio"}),
    ("Justiniškės", (25.204, 54.708, 25.235, 54.724), {"Taikos", "Rygos", "Justiniškių"}),
    ("Pašilaičiai", (25.211, 54.723, 25.240, 54.741), {"Žemynos", "Gabijos", "Medeinos"}),
)


def _residential(kind, activity):
    # A mapped shop can make the activity mixed without changing the use of
    # the apartment block itself. Do not generalise this to other mixed uses.
    # GRPK footprints can lack both mapped type fields. They need the same
    # unique residential register match as a generic OSM building.
    if kind in (None, "yes"):
        return (activity.get("mappedType") == kind and activity.get("use") == "residential"
                and activity.get("useEvidence") == "Derived from registered purpose and unique footprint containment")
    if kind not in {"apartments", "residential"}:
        return False
    if activity.get("use") == "residential":
        return True
    return (kind == activity.get("mappedType") == "apartments" and activity.get("use") == "mixed"
            and activity.get("useEvidence") == "Derived from residential classification and mapped premises"
            and bool(activity.get("premises")))


def _observed(props):
    fabric = props.get("fabric") or {}
    facts = fabric.get("facts") or {}
    activity = props.get("activity") or {}
    if (fabric.get("roof") != "flat" or fabric.get("review") or props.get("architecture_target")
            or props.get("roof_shape") not in (None, "flat") or props.get("roof_plan") or props.get("finish")
            or not _residential(props.get("building_type"), activity)
            or (fabric.get("use") or {}).get("value") != "residential"
            or activity.get("condition") not in (None, "unknown") or props.get("year_built_status") != "Observed"):
        return False
    uses = activity.get("registeredPurposes") or []
    if len(uses) != 1 or uses[0].get("code") != 140:
        return False
    if any(key in source for key in ("renovated", "renovated_year", "renovation", "renovation_year")
           for source in (props, fabric, activity)) or "renovation" in facts or "renovation_year" in facts:
        return False
    if any(not isinstance(f, dict) or f.get("conflict") or f.get("unread") for f in facts.values()):
        return False
    for key in ("year_built", "floors", "wall"):
        record = facts.get(key) or {}
        if record.get("source") != "lt-ntr-register" or record.get("status") != "Observed":
            return False
        if key == "wall":
            if record.get("value") != "panel" or props.get(key, "panel") != "panel":
                return False
        elif not isinstance(props.get(key), int) or props[key] != record.get("value"):
            return False
    plain = (fabric.get("family") == "panel" and fabric.get("rule") == "wall-panel"
             and fabric.get("evidence") == "Observed" and not fabric.get("variant") and not fabric.get("wall_color"))
    if "renovated" not in facts:
        return plain and "finish" not in facts and "renovated_year" not in facts

    # The city adapter already assigns a rendered finish and colour for a positive
    # register flag. Accept only that specific decision or an untouched panel shell.
    rendered = (fabric.get("family") == "rendered" and fabric.get("rule") == "register-renovated-block"
                and fabric.get("evidence") == "Estimated" and fabric.get("variant") == "renovated-apartment-block")
    if not (plain or rendered) or facts["renovated"].get("value") is not True:
        return False
    for key in ("renovated", "renovated_year"):
        if key in facts and (facts[key].get("source") != "lt-ntr-register"
                             or facts[key].get("status") not in {"Estimated", "Observed"}):
            return False
    if "renovated_year" in facts:
        year = facts["renovated_year"].get("value")
        if not isinstance(year, int) or year <= props["year_built"]:
            return False
    if "finish" in facts:
        finish = facts["finish"]
        return (rendered and finish.get("value") == "plaster" and finish.get("source") == "lt-ntr-register"
                and finish.get("status") == "Observed")
    return True


def _district(windows, activity, center):
    streets = {a["label"].split(" g. ")[0] for a in activity.get("addresses") or []
               if a.get("label") and " g. " in a["label"]}
    if len(streets) != 1:
        return None
    for name, (west, south, east, north), allowed in windows:
        if streets <= allowed and west <= center.x <= east and south <= center.y <= north:
            return name
    return None


def _dimensions(outline):
    # Ignore redundant OSM nodes on straight walls when counting recesses and long spans.
    metric = transform(outline, _METRIC.transform, interleaved=False)
    box = list(metric.minimum_rotated_rectangle.exterior.coords)
    depth, length = sorted((dist(box[0], box[1]), dist(box[1], box[2])))
    corners = list(metric.simplify(0.35).exterior.coords)
    span = max(dist(a, b) for a, b in zip(corners, corners[1:]))
    return length, depth, metric.area / (length * depth), span, len(corners) - 1


def classify(feature):
    """Return a scored facade estimate, or None to keep the current decision."""
    props = feature.get("properties") or {}
    if not feature.get("id") or not _observed(props):
        return None
    year, floors = props["year_built"], props["floors"]
    if floors not in (5, 9, 10, 12) or not 1955 <= year <= 1991:
        return None
    geometry = feature.get("geometry") or {}
    if geometry.get("type") != "Polygon":
        return None
    try:
        outline = shape(geometry)
        if outline.is_empty or not outline.is_valid or outline.interiors or outline.has_z:
            return None
        center = outline.centroid
        # Overall project extent, including areas outside all study windows.
        if not (25.02 <= center.x <= 25.49 and 54.56 <= center.y <= 54.84):
            return None
        length, depth, fill, span, corners = _dimensions(outline)
    except (GEOSException, KeyError, TypeError, ValueError, ZeroDivisionError):
        return None

    facts = props["fabric"]["facts"]
    shape_points, date_points = 5, 3
    windows = _EARLY + _LOGGIA + _RELIEF
    if "renovated" in facts:
        if not (18 <= length <= 160 and 10 <= depth <= 45 and fill >= .4):
            return None
        series, family = "Renovated", "panel-renovated"
        label = "Panel apartments, estimated renovation"
        form = "register renovation flag"
        if "renovated_year" in facts:
            form += f" ({facts['renovated_year']['value']})"
    elif floors in (10, 12):
        # The two compact plans recur in the sample. Storeys alone also match
        # long slabs, and do not identify a project number for either tower.
        if (floors == 12 and 1969 <= year <= 1978 and 21 <= length <= 25 and 14 <= depth <= 19
                and fill >= .90 and span >= .8 * length):
            form = "compact rectangular tower"
        elif (floors == 10 and 1982 <= year <= 1991 and 21 <= length <= 26 and 16 <= depth <= 20
              and .72 <= fill <= .93 and corners >= 12 and span <= 10):
            form = "compact stepped tower"
        else:
            return None
        series, family = "Tower", "panel-tower"
        label = "Panel apartments, estimated tower form"
    elif (1963 <= year <= 1968 and floors == 5 and 11 <= depth <= 13.5 and fill >= .96
          and span >= .8 * length and (55 <= length <= 61 or 90 <= length <= 97 or 118 <= length <= 123)):
        windows, series, family = _EARLY, "1-464A", "panel-balcony"
        form = "straight slab"
    elif (1978 <= year <= 1991 and 19 <= length <= 82 and 13.5 <= depth <= 20
          and .66 <= fill <= .93 and corners >= 12 and span <= 19 and span <= .8 * length):
        windows, series, family = _RELIEF, "120V", "panel-relief"
        form = "stepped outline"
        if not 1982 <= year <= 1990:
            date_points = 2
    elif 1968 <= year <= 1981:
        windows, series, family = _LOGGIA, "1-464LI", "panel-loggia"
        if not 1969 <= year <= 1978:
            date_points = 2
        lengths = (39, 71, 103) if floors == 5 else (47, 70, 94)
        if (10.5 <= depth <= 15.5 and fill >= .86 and span >= .7 * length
                and any(abs(length - size) <= 3 for size in lengths)):
            form = "slab with repeating sections"
            if not 11 <= depth <= 14:
                shape_points = 4
        elif (floors == 5 and 71 <= length <= 77 and 21 <= depth <= 25
              and .47 <= fill <= .56 and 36 <= span <= 42 and 6 <= corners <= 10):
            form = "angled pair of wings"
        else:
            return None
    else:
        return None

    district = _district(windows, props["activity"], center)
    bonus = int(district is not None)
    score = shape_points + date_points + 1 + bonus
    if score < 8:
        return None
    if series not in ("Tower", "Renovated"):
        label = f"Panel apartments, estimated {series} series"
    district = district or "Vilnius"
    reason = (f"{district}, {year} (+{date_points}), {floors} floors (+1), "
              f"{form}, {length:.1f} × {depth:.1f} m (+{shape_points}), street and window (+{bonus})")
    return dict(series=series, family=family, district=district, score=score, label=label, reason=reason)


def apply_series(feature, match):
    """Return a feature with an updated fabric. Keep the input and its original survey facts intact."""
    if match is None:
        return feature
    if match != classify(feature):
        raise ValueError("The reviewed series no longer matches this building")
    from harness.city_classify import WALL_PALETTES, seed_for

    family = match["family"]
    if family not in WALL_PALETTES:
        raise ValueError(f"The paired Tyaicoon engine with the {family} palette is required")
    palette = WALL_PALETTES[family]
    # One physical block may span several mapped buildings and street numbers.
    # Use a common fallback within an estate when the wall finish is unknown.
    props = feature["properties"]
    color = props["fabric"].get("wall_color") or palette[seed_for(match["district"]) % len(palette)]
    fabric = dict(props["fabric"], family=family, label=match["label"], wall_color=color,
                  evidence="Estimated", rule=f"vilnius-{family}", variant=family)
    fabric.pop("basis", None)
    return dict(feature, properties=dict(props, fabric=fabric))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Review panel estimates for a full, untiled Vilnius scene.")
    parser.add_argument("scene", type=Path)
    parser.add_argument("--output", type=Path, help="Write an updated scene to a new file using the paired engine.")
    args = parser.parse_args(argv)
    scene = json.loads(args.scene.read_bytes())
    buildings = (scene.get("buildings") or {}).get("features")
    if not isinstance(buildings, list):
        parser.error("Expected an untiled scene with buildings.features")
    models = {entry["target"] for entry in scene.get("architecture", [])}
    for i, building in enumerate(buildings):
        if building.get("id") in models:
            continue
        match = classify(building)
        if match:
            print(json.dumps(dict(id=building["id"], **match)))
            if args.output:
                buildings[i] = apply_series(building, match)
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(scene, output, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
