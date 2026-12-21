# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate low rooftop equipment for panel buildings without a reviewed roof."""

from math import atan2, cos, degrees, dist, isfinite, radians, sin

from shapely.affinity import affine_transform, rotate
from shapely.errors import GEOSException
from shapely.geometry import LineString, box, shape

if __package__:
    from .panel_series import compatible_panel_facts
else:
    from panel_series import compatible_panel_facts


_FAMILIES = {"panel-relief", "panel-balcony", "panel-loggia", "panel-tower", "panel-renovated"}
_RESERVED = {"roof_fixtures", "roof_caps", "roof_fixture_reference", "roof_cap_reference",
             "roof_housings", "roof_housing_reference", "roof_muted_lids",
             "roof_fixture_method", "roof_plan", "roof_finish", "roof_color", "roof_colour",
             "roof_colour_reference", "roof_material"}
_METHOD = ("Synthetic layout estimated from panel family, storeys and roof outline. "
           "Equipment positions and functions have not been surveyed.")


def _eligible(props, fabric):
    family = fabric.get("family")
    floors, height = props.get("floors"), props.get("height_m")
    facts, finish = fabric.get("facts", {}), props.get("finish", {})
    return (isinstance(family, str) and family in _FAMILIES and fabric.get("rule") == "vilnius-" + family
            and type(floors) is int and floors in (5, 9, 10, 12)
            and type(height) in (float, int) and isfinite(height) and height > 7
            and fabric.get("roof") == "flat" and props.get("roof_shape") in (None, "flat")
            and not props.get("architecture_target") and not fabric.get("review")
            and all(isinstance(part, dict) and _RESERVED.isdisjoint(part)
                    for part in (props, fabric, finish, facts))
            and compatible_panel_facts(facts))


def _section(family, floors, length, depth):
    # The reviewed compact towers and 120V sections typically have eight or nine
    # covers. The other families use a sparser approximation of repeated risers.
    if family == "panel-tower" or (family == "panel-renovated" and floors >= 10 and length < 30):
        return 1, [(x, y, 90) for side in (-1, 1) for end in (-1, 1)
                   for x, y in ((side * .29, end * .21), (side * .16, end * .14))] + [(-.06, .04, 90)]
    if family == "panel-relief" or (family == "panel-renovated" and depth >= 14 and length < 100):
        short = floors == 5 and length >= 30 and abs(length - round(length / 16) * 16) <= 3
        count = round(length / (16 if short else 23))
        units = [(side * .12, y, 0) for side in (-1, 1) for y in (-.20, .01, .20)]
        units.extend([(-.32, -.05, 0), (.32, -.05, 0)])
        if not short:
            units.append((0, .12, 90))
        return min(5, max(1, count)), units
    pitch = 15 if family == "panel-balcony" else 18 if floors == 5 else 23
    units = [(side * .18, end * .2, 0) for side in (-1, 1) for end in (-1, 1)]
    if family != "panel-balcony":
        units.extend([(-.09, 0, 90), (.09, 0, 90)])
    return min(8, max(1, round(length / pitch))), units


def _layout(roof, family, floors, reserved=()):
    # Align to the long side of the enclosing rectangle. A stepped block's
    # longest individual edge can be the short end wall.
    corners = list(roof.minimum_rotated_rectangle.exterior.coords)
    a, b = max(zip(corners, corners[1:]), key=lambda edge: dist(*edge))
    angle = round(degrees(atan2(b[1] - a[1], b[0] - a[0])), 2)
    angle = (angle + 90) % 180 - 90
    c, s = cos(radians(angle)), sin(radians(angle))
    aligned = rotate(roof, -angle, origin=(0, 0))
    left, bottom, right, top = aligned.bounds
    length, depth = right - left, top - bottom
    if not (17 <= length <= 165 and 9 <= depth <= 46):
        return []
    count, pattern = _section(family, floors, length, depth)
    pitch = length / count
    rows, occupied = [], list(reserved)
    boundary = roof.boundary
    for i in range(count):
        x = left + (i + .5) * pitch
        # Follow displaced sections and choose a continuous strip of roof on
        # a bent row. Check every final, rounded footprint against all rings.
        cut = aligned.intersection(LineString([(x, bottom - 1), (x, top + 1)]))
        strips = getattr(cut, "geoms", [cut])
        strip = max(strips, key=lambda g: g.length, default=None)
        if strip is None or strip.length < 7:
            continue
        mid = strip.centroid.y
        for along, across, turn in pattern:
            u, v = x + along * pitch, mid + across * min(strip.length, 18)
            east, north = round(c * u - s * v, 2), round(s * u + c * v, 2)
            bearing = round((angle + turn + 90) % 180 - 90, 2)
            width, size = (1.4, .9) if turn else (1.6, 1.0)
            rect = rotate(box(east - width / 2, north - size / 2, east + width / 2, north + size / 2), bearing)
            if (roof.contains(rect) and boundary.distance(rect) >= 1.0
                    and all(rect.distance(other) >= .9 for other in occupied)):
                rows.append([east, north, width, size, bearing])
                occupied.append(rect)
    return rows


def _checked_rectangles(roof, rows, occupied=()):
    """Recheck the metre offsets against the final tile frame, including inner courtyards."""
    placed = list(occupied)
    boundary = roof.boundary
    for x, y, w, d, angle in rows:
        if abs(x) > 600 or abs(y) > 600 or abs(angle) > 180:
            return None
        rect = rotate(box(x-w/2, y-d/2, x+w/2, y+d/2), angle)
        if (not roof.contains(rect) or boundary.distance(rect) < .4
                or any(rect.distance(other) < .75 for other in placed)):
            return None
        placed.append(rect)
    return placed[len(occupied):]


def apply_equipment(feature, *, origin_lat=54.7, measurement=None):
    """Use the scene origin latitude for the same metre scale as tileFrame."""
    props, geometry = feature.get("properties"), feature.get("geometry")
    if not isinstance(props, dict) or not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        return feature
    fabric = props.get("fabric")
    if not isinstance(fabric, dict) or not _eligible(props, fabric):
        return feature
    try:
        polygon = shape(geometry)
        if polygon.is_empty or not polygon.is_valid or polygon.has_z:
            return feature
        west, south, east, north = polygon.bounds
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90 and -90 < origin_lat < 90):
            return feature
        # The renderer uses the outer ring bounds, even for asymmetric wings and courtyards.
        mx, my = 111320 * cos(radians(origin_lat)), 111132
        roof = affine_transform(polygon, (mx, 0, 0, my, -mx * (west + east) / 2, -my * (south + north) / 2))
        result = dict(fabric)
        reserved = []
        if measurement:
            entry, source = measurement
            result.update(roof_color=entry["color"], roof_colour_reference=source)
            small = _checked_rectangles(roof, entry["fixtures"])
            housings = entry.get("housings", [])
            if housings and small is not None:
                reserved = _checked_rectangles(roof, housings, small) or []
                if reserved:
                    result.update(roof_housings=housings, roof_housing_reference=source)
            if small:
                result.update(roof_fixtures=entry["fixtures"], roof_fixture_reference=source)
                if entry.get("muted_lids"):
                    result["roof_muted_lids"] = entry["muted_lids"]
                return dict(feature, properties=dict(props, fabric=result))
        # A visible stair enclosure does not establish a pattern for small units.
        # Generate the latter independently, leaving the measured space clear.
        rows = _layout(roof.normalize(), fabric["family"], props["floors"], reserved)
    except (GEOSException, KeyError, TypeError, ValueError, IndexError):
        return feature
    if rows:
        result.update(roof_fixtures=rows, roof_fixture_method=_METHOD)
    elif reserved:
        # The paired renderer requires an equipment layout for a raised deck.
        del result["roof_housings"], result["roof_housing_reference"]
    if result == fabric:
        return feature
    return dict(feature, properties=dict(props, fabric=result))
