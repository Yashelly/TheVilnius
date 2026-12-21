# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate raised rectangular enclosures on flat panel roofs in 20 cm orthophotos."""

from math import atan2, ceil, cos, degrees, isfinite, radians

import numpy as np
from scipy import ndimage
from shapely import contains_xy
from shapely.affinity import affine_transform, rotate, translate
from shapely.errors import GEOSException
from shapely.geometry import Polygon, box, shape
from shapely.geometry.polygon import orient


def _ends(roof):
    """Find narrow projections with two similar, perpendicular returns in pixel space."""
    ring = orient(roof.simplify(1.25), sign=1).exterior
    points = np.asarray(ring.coords)[:-1]
    edges = np.roll(points, -1, axis=0) - points
    for i, edge in enumerate(edges):
        span = np.linalg.norm(edge)
        if not 15 <= span <= 30:
            continue
        across = edge / span
        inward = np.array([-across[1], across[0]])
        left, right = -edges[i - 1], edges[(i + 1) % len(edges)]
        if max(abs(left @ across), abs(right @ across)) > 2:
            continue
        a, b = left @ inward, right @ inward
        if min(a, b) >= 10 and abs(a - b) <= 8 and max(a, b) <= 35:
            yield points[i] + edge / 2, across, inward, span, ceil(max(a, b))


def _measure(end, roof, rgb, level, centre):
    """Follow both bright rims from the projecting end onto the main roof."""
    tip, across, inward, span, shoulder = end
    # Sample in local axes. Integer pixel coordinates refer to corners.
    y, x = np.mgrid[0:61, -26:27]
    points = tip + x[..., None] * across + y[..., None] * inward
    coords = np.moveaxis(points[..., ::-1] - .5, -1, 0)
    gray = np.mean([ndimage.map_coordinates(c, coords, order=1) for c in np.moveaxis(rgb, 2, 0)], axis=0)
    bright = gray > max(160, level + 27)
    # The inner crosspiece can have a break in its middle. Require evidence
    # on both halves and at least 2.4 m of continuation beyond the returns.
    mid = x.shape[1] // 2
    half = round(span * .3)
    bars = np.minimum(bright[:, mid-half:mid].mean(axis=1), bright[:, mid+1:mid+1+half].mean(axis=1))
    start = max(25, shoulder + 12)
    stop = start + int(bars[start:].argmax())
    if bars[:6].max() < .6 or bars[stop] < .55:
        return None

    section = slice(shoulder + 3, stop)
    support = bright[section].mean(axis=0)
    offsets = np.arange(max(5, round(span / 2) - 6), round(span / 2) + 3)
    left = mid - offsets[support[mid-offsets].argmax()]
    right = mid + offsets[support[mid+offsets].argmax()]
    if min(support[left], support[right]) < .7 or bright[section, left+2:right-1].mean() > .25:
        return None

    # A same-level bay also has a parapet. Count only a broad, sustained
    # shadow *inside* the main roof, beyond one of the two measured rims.
    inside = contains_xy(roof, points[..., 0], points[..., 1])
    shadow = (gray < level - 37) & inside
    strips = (shadow[section, left-8:left-2], shadow[section, right+3:right+9])
    if max((strip.sum(axis=1) >= 3).mean() for strip in strips) < .6:
        return None

    # Inset the end by three pixels and the inner edge by one. Keep the
    # measured width within the projecting neck, including either return.
    pos = tip + inward * ((stop + 2) / 2) - centre
    width = round((stop - 4) * .2, 2)
    depth = round(float(min(right - left, span - 5)) * .2, 2)
    if not (2 <= depth <= 5 and 4 <= width <= 12 and width >= depth):
        return None
    angle = (round(-degrees(atan2(inward[1], inward[0])), 1) + 90) % 180 - 90
    return [round(float(pos[0]) * .2, 2), round(float(-pos[1]) * .2, 2), width, depth, round(angle, 1)]


def _rectangle(row):
    x, y, w, d, angle = row
    return rotate(box(x-w/2, y-d/2, x+w/2, y+d/2), angle)


def measure_housings(feature, pixels, rgb, reading, *, origin_lat=54.7):
    """Estimate footprints from aligned rims and shadows. Function and height remain unknown."""
    if (not isinstance(reading, dict) or reading.get("status") != "accepted"
            or not isinstance(reading.get("fixtures"), list)
            or not isinstance(pixels, Polygon) or not pixels.is_valid or pixels.is_empty or pixels.has_z
            or not isinstance(rgb, np.ndarray) or rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8):
        return []
    try:
        props = feature["properties"]
        if props["fabric"]["roof"] != "flat" or props.get("roof_shape") not in (None, "flat"):
            return []
        dx, dy = reading["offset_px"]
        if type(dx) is not int or type(dy) is not int:
            return []
        roof = translate(pixels, dx, dy)
        l, t, r, b = roof.bounds
        if min(l, t, rgb.shape[1]-r, rgb.shape[0]-b) < 8:
            return []
        ends = list(_ends(roof))
        if not ends:
            return []
        centre = np.array([(l+r)/2, (t+b)/2])
        polygon = shape(feature["geometry"])
        if (not isinstance(polygon, Polygon) or polygon.is_empty or not polygon.is_valid
                or polygon.has_z or not -90 < origin_lat < 90):
            return []
        west, south, east, north = polygon.bounds
        mx, my = 111320 * cos(radians(origin_lat)), 111132
        outline = affine_transform(polygon, (mx, 0, 0, my, -mx*(west+east)/2, -my*(south+north)/2))
        check = affine_transform(roof, (.2, 0, 0, -.2, -.2 * centre[0], .2 * centre[1]))
        if outline.boundary.hausdorff_distance(check.boundary) > .5:
            return []
        median = reading["median_rgb"]
        if len(median) != 3 or not all(0 <= c <= 255 for c in median):
            return []
        level = float(np.mean(median))
        occupied = []
        for fixture in reading["fixtures"]:
            if not all(isfinite(v) for v in fixture) or min(fixture[2:4]) <= 0:
                return []
            occupied.append(_rectangle(fixture))
        rows = []
        for end in ends:
            row = _measure(end, roof, rgb, level, centre)
            if not row:
                continue
            unit = _rectangle(row)
            if (outline.contains(unit) and outline.boundary.distance(unit) >= .4
                    and all(unit.distance(other) >= .75 for other in occupied)):
                rows.append(row)
                occupied.append(unit)
        return sorted(rows) if len(rows) <= 8 else []
    except (GEOSException, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return []
