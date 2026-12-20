# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate a facade family for documented Vilnius panel estates before tiling a scene."""

from math import dist

from pyproj import Transformer
from shapely import transform
from shapely.errors import GEOSException
from shapely.geometry import shape


_METRIC = Transformer.from_crs(4326, 3346, always_xy=True)

# Study windows and street corridors, not administrative boundaries. The same street
# can pass through several estates, so both a spatial and an address check are required.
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
    ("Justiniškės", (25.204, 54.708, 25.235, 54.724), {"Taikos", "Rygos", "Justiniškių"}),
    ("Pašilaičiai", (25.211, 54.723, 25.240, 54.741), {"Žemynos", "Gabijos", "Medeinos"}),
)


def _residential(kind, activity):
    # A mapped shop can make the activity mixed without changing the use of
    # the apartment block itself. Do not generalise this to other mixed uses.
    if kind == "yes":
        return (activity.get("mappedType") == "yes" and activity.get("use") == "residential"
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
    if (fabric.get("family") != "panel" or fabric.get("roof") != "flat"
            or fabric.get("rule") != "wall-panel" or fabric.get("evidence") != "Observed"
            or fabric.get("review") or fabric.get("wall_color") or fabric.get("variant")
            or props.get("roof_shape") not in (None, "flat") or props.get("roof_plan") or props.get("finish")
            or not _residential(props.get("building_type"), activity)
            or (fabric.get("use") or {}).get("value") != "residential"
            or activity.get("condition") not in (None, "unknown") or props.get("year_built_status") != "Observed"):
        return False
    uses = activity.get("registeredPurposes") or []
    if len(uses) != 1 or uses[0].get("code") != 140:
        return False
    if any(key in source for key in ("renovated", "renovated_year", "renovation", "renovation_year")
           for source in (facts, props, fabric, activity)):
        return False
    if "finish" in facts or any(not isinstance(f, dict) or f.get("conflict") or f.get("unread")
                                for f in facts.values()):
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
    return True


def _district(windows, activity, center):
    streets = {a["label"].split(" g. ")[0] for a in activity.get("addresses", [])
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
    """Return an estimated series, renderer family, label and reason, or None to keep the current facade."""
    props = feature.get("properties") or {}
    if not feature.get("id") or not _observed(props) or props["floors"] not in (5, 9):
        return None
    year, floors = props["year_built"], props["floors"]
    if 1963 <= year <= 1967 and floors == 5:
        windows, series, family = _EARLY, "1-464A", "panel-balcony"
    elif 1969 <= year <= 1978:
        windows, series, family = _LOGGIA, "1-464LI", "panel-loggia"
    elif 1982 <= year <= 1990:
        windows, series, family = _RELIEF, "120V", "panel-relief"
    else:
        return None
    geometry = feature.get("geometry") or {}
    if geometry.get("type") != "Polygon":
        return None
    try:
        outline = shape(geometry)
    except (GEOSException, KeyError, TypeError, ValueError):
        return None
    if outline.is_empty or not outline.is_valid or outline.interiors or outline.has_z:
        return None
    district = _district(windows, props["activity"], outline.centroid)
    if district is None:
        return None
    length, depth, fill, span, corners = _dimensions(outline)
    if series == "1-464A":
        # Straight four-, six- and eight-section rows in the Žirmūnai study area.
        if not (11 <= depth <= 13.5 and fill >= .96 and span >= .8 * length
                and (55 <= length <= 61 or 90 <= length <= 97 or 118 <= length <= 123)):
            return None
        form = "straight slab"
    elif series == "1-464LI":
        lengths = (39, 71, 103) if floors == 5 else (47, 70, 94)
        if (11 <= depth <= 14 and fill >= .86 and span >= .7 * length
                and any(abs(length - size) <= 3 for size in lengths)):
            form = "slab with repeating sections"
        elif (district == "Lazdynai" and floors == 5 and 71 <= length <= 77 and 21 <= depth <= 25
              and .47 <= fill <= .56 and 36 <= span <= 42 and 6 <= corners <= 10):
            form = "angled pair of wings"
        else:
            return None
    else:
        # The repeated setbacks distinguish the later plans from a plain rectangular slab.
        if not (19 <= length <= 82 and 13.5 <= depth <= 20 and .66 <= fill <= .93
                and corners >= 12 and span <= 19 and span <= .8 * length):
            return None
        form = "stepped outline"
    reason = f"{district}, {year}, {floors} floors, {form} ({length:.1f} × {depth:.1f} m)"
    return dict(series=series, family=family, district=district,
                label=f"Panel apartments, estimated {series} series", reason=reason)


def apply_series(feature, match):
    """Return a feature with an updated fabric. Keep the input and its original survey facts intact."""
    if match is None:
        return feature
    if match != classify(feature):
        raise ValueError("The reviewed series no longer matches this building")
    from harness.city_classify import WALL_PALETTES, seed_for

    family = match["family"]
    palette = WALL_PALETTES[family]
    # One physical block may span several mapped buildings and street numbers.
    # Use a common fallback within an estate when the wall finish is unknown.
    color = palette[seed_for(match["district"]) % len(palette)]
    props = feature["properties"]
    fabric = dict(props["fabric"], family=family, label=match["label"], wall_color=color,
                  evidence="Estimated", rule=f"vilnius-{family}", variant=family)
    fabric.pop("basis", None)
    return dict(feature, properties=dict(props, fabric=fabric))
