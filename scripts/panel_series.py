# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate a facade family for documented Vilnius panel estates before tiling a scene."""

import argparse
import json
import re
from math import dist, isfinite
from pathlib import Path

from pyproj import Transformer
from shapely import transform
from shapely.errors import GEOSException
from shapely.geometry import shape


_METRIC = Transformer.from_crs(4326, 3346, always_xy=True)

# A small set of completed projects where the register had no renovation flag.
# Require both identifiers so an address or a superseded footprint alone cannot select a project.
_CONFIGS = Path(__file__).resolve().parents[1] / "configs"
_COMPLETIONS = json.loads((_CONFIGS / "vilnius-panel-renovations.json").read_bytes())
_PHOTOS = json.loads((_CONFIGS / "vilnius-panel-colours.json").read_bytes())
_ACCENTS = ("gable_color", "balcony_color", "entrance_color")

# The original renovated-apartment-block preset used this exact sequence by ID.
# Only replace a reproducible preset choice. Any other recorded colour takes precedence.
_OLD_PRESET = ("#ead9a0", "#e2b8a2", "#cfdcc6", "#c4d1da", "#e6ddcc")
_PLASTER = ("#d5d2c8", "#dbd8cf", "#cdcac2")
_INSULATED = ("#e4dfd3", "#d9d9d3", "#dfd6c7", "#d7dcdb", "#dedbd1")


def _address_labels(activity):
    """A missing or malformed label makes the whole address set inconclusive."""
    labels = set()
    for address in activity.get("addresses") or []:
        label = address.get("label") if isinstance(address, dict) else None
        if not isinstance(label, str) or not label.strip():
            return set()
        labels.add(label)
    return labels


def _at_address(entry, activity):
    if entry and _address_labels(activity) == {entry["address"]}:
        return entry
    return None


def _existing_color(feature):
    fabric = feature["properties"]["fabric"]
    color = fabric.get("wall_color")
    if (not color or fabric.get("rule") != "register-renovated-block" or color not in _OLD_PRESET
            or any(k in fabric["facts"] for k in ("color", "wall_color", "colour", "wall_colour"))):
        return color
    # Standalone review cannot verify a preset without the engine. Keep the existing paint.
    try:
        from harness.city_classify import seed_for
    except ModuleNotFoundError as error:
        if error.name not in ("harness", "harness.city_classify"):
            raise
        return color
    return None if color == _OLD_PRESET[seed_for(feature["id"]) % len(_OLD_PRESET)] else color


def _photo_estimate(feature, family):
    props = feature["properties"]
    photo = _at_address(_PHOTOS.get(feature["id"]), props["activity"])
    if not photo:
        return None
    fabric = props["fabric"]
    facts = fabric["facts"]
    # A new renovation or a different building on the same plot invalidates the review.
    if (photo["family"] != family or photo["floors"] != props["floors"]
            or photo["year_built"] != props["year_built"]
            or photo.get("renovated_year") != facts.get("renovated_year", {}).get("value")
            or any(fabric.get(key) for key in _ACCENTS) or _existing_color(feature)
            or any(key in facts for key in ("color", "colour", "wall_color", "wall_colour", *_ACCENTS))):
        return None
    return {k: photo[k] for k in ("wall_color", *_ACCENTS, "source", "reference") if k in photo}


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


def compatible_panel_facts(facts):
    """Keep the original register facts, including the base profile's vocabulary notes."""
    if not isinstance(facts, dict):
        return False
    for key, fact in facts.items():
        if not isinstance(fact, dict) or fact.get("conflict"):
            return False
        # The base profile marks finishes absent from its vocabulary as unread.
        # This classifier already understands concrete on an unrenovated panel shell.
        if fact.get("unread") and not (key == "finish" and fact["unread"] is True
                                       and fact.get("source") == "lt-ntr-register"
                                       and fact.get("status") == "Observed" and fact.get("value") == "concrete"):
            return False
    return True


def _observed(props):
    fabric = props.get("fabric") or {}
    facts = fabric.get("facts") or {}
    activity = props.get("activity") or {}
    mapped = props.get("finish") or {}
    if mapped and (not isinstance(mapped, dict) or mapped.get("wall_material") != "concrete"
                   or set(mapped) - {"wall_material", "source"}):
        return False
    if (fabric.get("roof") != "flat" or fabric.get("review") or props.get("architecture_target")
            or props.get("roof_shape") not in (None, "flat") or props.get("roof_plan") or fabric.get("wall_finish")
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
    if not compatible_panel_facts(facts):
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
        if "renovated_year" in facts:
            return False
        if "finish" not in facts:
            return plain
        finish = facts["finish"]
        if finish.get("source") != "lt-ntr-register" or finish.get("status") != "Observed":
            return False
        if finish.get("value") == "concrete":
            return plain
        # A plaster finish says nothing about insulation or a renovation date.
        return (not mapped and finish.get("value") == "plaster" and fabric.get("family") == "rendered"
                and fabric.get("rule") == "register-rendered-block" and fabric.get("evidence") == "Derived"
                and not fabric.get("variant") and not fabric.get("wall_color"))

    if mapped:
        return False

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
    streets = set()
    for label in _address_labels(activity):
        match = re.fullmatch(r"(.+) g\. [0-9]+[A-Za-z]?", label)
        if not match:
            return None
        streets.add(match.group(1))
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
    edges = [dist(a, b) for a, b in zip(corners, corners[1:])]
    return length, depth, metric.area / (length * depth), max(edges), edges


def _early_rectangle(year, length, depth, center):
    # Neither the short Žirmūnai rows nor the earliest rectangular plans
    # establish a project number from the outline alone.
    if 1967 <= year <= 1968:
        return 35 <= length <= 37 and 11.5 <= depth <= 12.5
    if 1959 <= year <= 1964 and 11.5 <= depth <= 13.6:
        return (74 <= length <= 80 or
                (57 <= length <= 62 and 25.23 <= center.x <= 25.27 and 54.66 <= center.y <= 54.69))
    return False


def _unequal_sections(length, span, edges):
    # Look for the junction on both faces, including across the ring's starting
    # vertex. A small end projection can shorten one long wall by up to 4 m.
    if not (len(edges) in (8, 10) and 35 <= length - span <= 40
            and (69 <= span <= 73 or 101 <= span <= 105)):
        return False
    ring = edges[-1:] + edges + edges[:1]
    junctions = 0
    for a, step, b in zip(ring, ring[1:], ring[2:]):
        if 2 <= step <= 5 and 35 <= min(a, b) <= 40 and max(a, b) >= span - 4:
            junctions += 1
    return junctions == 2


def _additional_profile(year, floors, length, depth, fill, span, edges):
    """Recognise longer rows after the usual use, register, roof and polygon checks."""
    corners = len(edges)
    # Area divided by the long side gives the average occupied depth. It stays
    # close to a slab's depth even when offset wings widen the enclosing box.
    occupied = depth * fill
    # Two short offset sections recur on the first nine-storey rows. Both ends
    # are about 12 m wide, with four long walls and short connecting returns.
    if (floors == 9 and 1965 <= year <= 1967 and 37 <= length <= 39.5
            and 14.5 <= depth <= 19.5 and 12 <= occupied <= 14
            and 8 <= corners <= 10 and 19 <= span <= 21.5
            and sum(16 <= edge <= 21.5 for edge in edges) == 4
            and sum(11.5 <= edge <= 14 for edge in edges) == 2):
        return "Offset row", "two offset nine-storey sections"
    if floors in (5, 9) and 1978 <= year <= 1991:
        # Count corners per metre after simplification. Long buildings need
        # correspondingly more setbacks to qualify as a repeating stepped plan.
        if (42 <= length <= 112 and 15 <= depth <= 29 and .47 <= fill <= .90
                and 11.5 <= occupied <= 14.5 and .5 <= corners / length <= .95
                and 7 <= span <= (15 if floors == 5 else 19)):
            return "120V", "stepped row with repeated setbacks"
    # An enclosing rectangle includes a large empty corner on bent blocks.
    # Require the repeated short returns of the wings as well as a low fill.
    if (floors in (5, 9) and 1978 <= year <= 1991 and 42 <= length <= 105
            and 25 <= depth <= 42 and .34 <= fill <= .60 and 12 <= occupied <= 18
            and .6 <= corners / length <= 1.05 and 9 <= span <= 15
            and sum(.7 <= edge <= 2.5 for edge in edges) >= .25 * corners):
        return "Stepped wings", "angled wings with repeated short returns"
    if floors == 5 and 1968 <= year <= 1978 and 11 <= occupied <= 13:
        if (year <= 1971 and 14 <= depth <= 17 and 11.5 <= occupied <= 12.5
                and _unequal_sections(length, span, edges)):
            return "Offset row", "staggered row of unequal sections"
        # Two or three offset sections share a long wall module of roughly 39 m.
        if (14 <= depth <= 17 and 35 <= span <= 41 and 8 <= corners <= 24
                and any(abs(length - count * span) <= 4 for count in (2, 3))):
            return "1-464LI", "staggered row of repeated sections"
        # On a bent three-section row, two consecutive sections can share
        # one uninterrupted wall, or each can be slightly offset from the next.
        if (105 <= length <= 115 and 24 <= depth <= 30 and 6 <= corners <= 10
                and (35 <= span <= 41 or 70 <= span <= 76)):
            return "1-464LI", "angled three-section row"
    return None


def classify(feature):
    """Return a scored facade estimate, or None to keep the current decision."""
    props = feature.get("properties") or {}
    if not feature.get("id") or not _observed(props):
        return None
    year, floors = props["year_built"], props["floors"]
    if floors not in (5, 9, 10, 12) or not 1955 <= year <= 2000:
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
        length, depth, fill, span, edges = _dimensions(outline)
        corners = len(edges)
    except (GEOSException, KeyError, TypeError, ValueError, ZeroDivisionError):
        return None

    facts = props["fabric"]["facts"]
    shape_points, date_points = 5, 3
    label = None
    windows = _EARLY + _LOGGIA + _RELIEF
    completion = _at_address(_COMPLETIONS["projects"].get(feature["id"]), props["activity"])
    # Observed plaster is compatible with a completed project but cannot prove one.
    if completion and ("renovated" in facts or props.get("finish")
                       or facts.get("finish", {}).get("value") not in (None, "plaster")):
        completion = None
    if year > 1991:
        # Repeated stepped plans continued after the historical study period.
        # Match the layout alone, without assigning a Soviet series or extending
        # any of the historical rules to later construction.
        if ("renovated" in facts or completion or floors not in (5, 9)
                or not (20 <= length <= 160 and 15 <= depth <= 22 and .65 <= fill <= .91
                        and 12.5 <= depth * fill <= 15.5 and 6.5 <= span <= 14.5
                        and 18 <= corners and .58 <= corners / length <= 1.1
                        and sum(.65 <= edge <= 2.5 for edge in edges) >= .25 * corners)):
            return None
        windows, series, family = (), "Later stepped row", "panel-relief"
        form = "stepped sections with short returns"
        label = "Panel apartments, estimated stepped layout"
        date_points = 2
    elif "renovated" in facts or completion:
        if not (18 <= length <= 160 and 10 <= depth <= 45 and fill >= .4):
            return None
        series, family = "Renovated", "panel-renovated"
        label = "Panel apartments, estimated renovation"
        form = "register renovation flag"
        if completion:
            form = f"documented completion on {completion['completed']}"
            label = f"Panel apartments, estimated facade after renovation ({completion['completed'][:4]})"
        elif "renovated_year" in facts:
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
          and span >= .8 * length and (55 <= length <= 62 or 90 <= length <= 97 or 118 <= length <= 123)):
        windows, series, family = _EARLY, "1-464A", "panel-balcony"
        form = "straight slab"
    elif (floors == 5 and corners == 4 and fill >= .98 and span >= .98 * length
          and _early_rectangle(year, length, depth, center)):
        windows, series, family = _EARLY, "Early slab", "panel-balcony"
        form = "early rectangular row"
        label = "Panel apartments, estimated early balcony layout"
    elif (1978 <= year <= 1991 and 19 <= length <= 82 and 13.5 <= depth <= 20
          and .66 <= fill <= .93 and corners >= 12 and span <= 19 and span <= .8 * length):
        windows, series, family = _RELIEF, "120V", "panel-relief"
        form = "stepped outline"
        if not 1982 <= year <= 1990:
            date_points = 2
    elif extra := _additional_profile(year, floors, length, depth, fill, span, edges):
        series, form = extra
        if series in ("120V", "Stepped wings"):
            windows, family = _RELIEF, "panel-relief"
            if series == "Stepped wings":
                label = "Panel apartments, estimated stepped layout on angled wings"
            if not 1982 <= year <= 1990:
                date_points = 2
        else:
            windows, family = _LOGGIA, "panel-loggia"
            if series == "Offset row":
                label = "Panel apartments, estimated loggia layout on offset sections"
            if year == 1968:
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
    if label is None:
        label = f"Panel apartments, estimated {series} series"
    district = district or "Vilnius"
    reason = (f"{district}, {year} (+{date_points}), {floors} floors (+1), "
              f"{form}, {length:.1f} × {depth:.1f} m (+{shape_points}), street and window (+{bonus})")
    result = dict(series=series, family=family, district=district, score=score, label=label, reason=reason)
    if completion:
        result["completion"] = {"source": _COMPLETIONS["source"], **completion}
    elif photo := _photo_estimate(feature, family):
        result["photo"] = photo
        result["reason"] += ", colour estimated from a photograph"
    if family != "panel-renovated" and facts.get("finish", {}).get("value") == "plaster":
        result["wall_finish"] = "plaster"
        result["reason"] += ", recorded plaster finish"
        result["label"] += " with plaster finish"
    return result


def review(feature, *, register_storeys=False):
    """Return the input for apply_series and its match. Never change an unmatched building."""
    props = feature.get("properties") or {}
    if (not register_storeys or props.get("floors") is not None or props.get("floors_source")
            or props.get("height_status") != "Synthetic" or props.get("height_source") != "District massing rules"):
        return feature, classify(feature)

    fabric = props.get("fabric") or {}
    facts = fabric.get("facts") or {}
    count = facts.get("floors")
    floors = count.get("value") if isinstance(count, dict) else None
    area = props.get("footprint_area_m2")
    uses = (props.get("activity") or {}).get("registeredPurposes")
    if ("storey_m" in fabric or type(floors) is not int or floors not in (5, 9, 10, 12)
            or type(area) not in (int, float) or not isfinite(area) or area <= 0
            or not isinstance(uses, list) or len(uses) != 1 or not isinstance(uses[0], dict)
            or not uses[0].get("record")):
        return feature, None
    source = uses[0].get("source")
    if source not in ("https://data.gov.lt/datasets/2838/", "https://data.gov.lt/datasets/2838/?resource_version=1443"):
        return feature, None

    # Only replace an exact built-in footprint guess. A custom height rule may encode a local survey.
    from harness.ordinary_defaults import STOREY_HEIGHT_M, estimated_height

    if (props.get("height_m"), props.get("height_method")) != estimated_height(area):
        return feature, None
    updated = dict(props, floors=floors, floors_source=source, height_status="Estimated",
                   height_m=round(floors * STOREY_HEIGHT_M, 2), height_source=source,
                   height_method=f"Register storeys multiplied by {STOREY_HEIGHT_M:g} m")
    candidate = dict(feature, properties=updated)
    # The existing checks still require observed register facts and a compatible footprint.
    match = classify(candidate)
    return (candidate, match) if match else (feature, None)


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
    props = feature["properties"]
    color = _existing_color(feature)
    if "photo" in match:
        color = match["photo"].get("wall_color")
    if not color and "completion" in match:
        color = match["completion"].get("design_wall_color")
    if not color:
        palette, key = WALL_PALETTES[family], match["district"]
        if family == "panel-renovated" or match.get("wall_finish") == "plaster":
            # Share a fallback across sections, including those without an address.
            palette = _INSULATED if family == "panel-renovated" else _PLASTER
            if key != "Vilnius":
                streets = {a["label"].rsplit(" ", 1)[0] for a in props["activity"].get("addresses") or []
                           if a.get("label")}
                if len(streets) == 1:
                    key = next(iter(streets))
        color = palette[seed_for(key) % len(palette)]
    fabric = dict(props["fabric"], family=family, label=match["label"], wall_color=color,
                  evidence="Estimated", rule=f"vilnius-{family}", variant=family)
    if "apartment_entrances" in fabric and "panel_entrances" not in fabric:
        fabric["panel_entrances"] = fabric.pop("apartment_entrances")
    if "completion" in match:
        # Keep external evidence in the inspection record, separate from the register.
        fabric["renovation_project"] = dict(match["completion"])
    if "photo" in match:
        photo = match["photo"]
        fabric["colour_reference"] = {k: photo[k] for k in ("source", "reference")}
        fabric.update({key: photo[key] for key in _ACCENTS if key in photo})
    if "wall_finish" in match:
        fabric["wall_finish"] = match["wall_finish"]
    fabric.pop("basis", None)
    return dict(feature, properties=dict(props, fabric=fabric))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Review panel estimates for a full, untiled Vilnius scene.")
    parser.add_argument("scene", type=Path)
    parser.add_argument("--register-storeys", action="store_true",
                        help="Use observed register storeys for matching blocks with only a default footprint height.")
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
        candidate, match = review(building, register_storeys=args.register_storeys)
        if match:
            report = dict(id=building["id"], **match)
            if candidate is not building:
                props = candidate["properties"]
                report.update(register_floors=props["floors"], previous_height_m=building["properties"]["height_m"],
                              estimated_height_m=props["height_m"], register_source=props["floors_source"])
            print(json.dumps(report))
            if args.output:
                buildings[i] = apply_series(candidate, match)
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(scene, output, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
