# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure a single flat panel roof in a north-up 20 cm orthophoto."""

from math import atan2, ceil, cos, degrees, dist, floor, radians

import numpy as np
from scipy import ndimage, signal
from shapely import contains_xy
from shapely.affinity import affine_transform, rotate, translate
from shapely.errors import GEOSException
from shapely.geometry import Polygon, box, shape


def _window(polygon):
    x, y, right, bottom = polygon.bounds
    return floor(x), floor(y), ceil(right), ceil(bottom)


def _alignment(pixels, rgb, limit, *, rim=False):
    left, top, right, bottom = _window(pixels)
    height, width = rgb.shape[:2]
    # The extra pixels keep both Gaussian kernels away from artificial crop edges.
    pad = limit + (32 if rim else 12)
    x0, y0 = max(0, left - pad), max(0, top - pad)
    patch = rgb[y0:bottom + pad, x0:right + pad].astype(np.float32)
    gray = patch.mean(axis=2)
    if rim:
        # A sunlit parapet is brighter than its local surroundings. Allow a
        # two-pixel inset between the roof outline and the top of the parapet.
        ridge = (gray > 150) & (gray - ndimage.gaussian_filter(gray, 6) >= 20)
        edges = ndimage.gaussian_filter(ndimage.maximum_filter(ridge, size=5).astype(np.float32), 1.)
    else:
        contrast = ndimage.gaussian_gradient_magnitude(gray, 1.1)
        edges = ndimage.gaussian_filter(np.minimum(contrast / 11, 1.), 1.8)
    y, x = np.mgrid[top:bottom, left:right]
    mask = contains_xy(pixels, x + .5, y + .5)
    border = mask & ~ndimage.binary_erosion(mask)
    if border.sum() < 60:
        return None
    dx, dy = min(left, limit), min(top, limit)
    plane = edges[top-y0-dy:min(height, bottom+limit)-y0, left-x0-dx:min(width, right+limit)-x0]
    scores = signal.correlate(plane, border.astype(np.float32), mode="valid", method="fft") / border.sum()
    i, j = np.unravel_index(scores.argmax(), scores.shape)
    # Ignore the neighbouring pixels of this same match when measuring ambiguity.
    rows, cols = np.ogrid[:scores.shape[0], :scores.shape[1]]
    alternatives = scores[(rows - i)**2 + (cols - j)**2 > 15**2]
    if not alternatives.size:
        return None
    return int(j - dx), int(i - dy), float(scores[i, j]), float(scores[i, j] - alternatives.max())


def _surface(roof, rgb):
    inner = roof.buffer(-9)
    if inner.is_empty:
        return None
    x0, y0, x1, y1 = _window(inner)
    y, x = np.mgrid[y0:y1, x0:x1]
    samples = rgb[y0:y1, x0:x1][contains_xy(inner, x + .5, y + .5)].astype(np.float32)
    brightness = samples.mean(axis=1)
    neutral = ((brightness > 68) & (brightness < 205) & (np.ptp(samples, axis=1) < 44)
               & (samples[:, 1] < (samples[:, 0] + samples[:, 2]) * .5 + 8))
    if neutral.sum() < 250:
        return None
    centre = np.median(samples[neutral], axis=0)
    field = neutral & (np.abs(samples - centre).max(axis=1) <= 21)
    if field.mean() < .70:
        return None
    return np.median(samples[field], axis=0).round().astype(int), round(float(field.mean()), 3)


def _rect(row, trim=0):
    x, y, width, depth, angle = row
    w, d = max(.8, round(width - trim, 2)), max(.5, round(depth - trim, 2))
    bounds = rotate(box(x - w / 2, y - d / 2, x + w / 2, y + d / 2), angle)
    return [x, y, w, d, angle], bounds


def _space(rows, outline):
    if not 5 <= len(rows) <= 48:
        return [], "Insufficient repetition or too many components"
    # A distant isolated reflection is poor evidence of a repeated installation.
    for i, row in enumerate(rows):
        if not any(j != i and dist(row[:2], other[:2]) <= 7 for j, other in enumerate(rows)):
            return [], "Isolated bright patch"
    # Check before trimming. Never turn a merged highlight into two separate units.
    boxes = [_rect(row)[1] for row in rows]
    trims = [0.] * len(rows)
    boundary = outline.boundary
    for i, unit in enumerate(boxes):
        if not outline.contains(unit) or boundary.distance(unit) < .4:
            return [], "Layout touches a parapet or courtyard"
        for j, other in enumerate(boxes[:i]):
            if unit.intersects(other):
                return [], "Overlapping highlights"
            if unit.distance(other) >= .75:
                continue
            # Trim each side of the pair equally. Further insets can only enlarge the gap.
            for step in range(1, 13):
                amount = .05 * step
                if _rect(rows[i], amount)[1].distance(_rect(rows[j], amount)[1]) >= .75:
                    trims[i] = max(trims[i], amount)
                    trims[j] = max(trims[j], amount)
                    break
            else:
                return [], "Insufficient space between fixtures"
    return [_rect(row, trim)[0] for row, trim in zip(rows, trims)], "Repeated bright patches next to shadows"


def _patches(mask):
    """Separate compact regions from parapets and other long, connected features."""
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    centres, large = [], set()
    for label, region in enumerate(ndimage.find_objects(labels), 1):
        sy, sx = region
        h, w = sy.stop - sy.start, sx.stop - sx.start
        if max(h, w) > 13:
            large.add(label)
        elif min(h, w) >= 3 and (labels[region] == label).sum() >= max(12, .35 * h * w):
            centres.append(((sx.start + sx.stop) / 2, (sy.start + sy.stop) / 2))
    return centres, labels, large


def _repeated_layout(rows, gray, inside, level, centre, axis):
    """Look for two copies of a section where some lids have low contrast.

    A relaxed threshold alone confuses the parapet with a lid. Require a compact
    shadow for every patch, a shared light direction and the same pattern twice.
    Keep the stronger measurements wherever available.
    """
    if not 4 <= len(rows) <= 48:
        return rows
    shadows, _, _ = _patches(inside & (gray < level - 37))
    if not 6 <= len(shadows) <= 64:
        return rows
    bright, labels, large = _patches(inside & (gray > level + 14))
    pairs = []
    for point in bright:
        nearby = [s for s in shadows if 3 <= dist(point, s) <= 10]
        if len(nearby) == 1:
            pairs.append((point, nearby[0]))
    if not 6 <= len(pairs) <= 48 or len(pairs) % 2 or len({s for _, s in pairs}) != len(pairs):
        return rows
    points, dark = np.asarray(pairs).transpose(1, 0, 2)
    offsets = points - dark
    if np.max(np.linalg.norm(offsets - np.median(offsets, axis=0), axis=1)) > 2:
        return rows
    # Compare halves along the building's long axis in pixel space.
    first, second = np.split(points[np.argsort(points @ axis)], 2)
    shift = second.mean(axis=0) - first.mean(axis=0)
    distances = np.linalg.norm(first[:, None] + shift - second, axis=2)
    if any(np.any((distances < 2.5).sum(axis=k) != 1) for k in (0, 1)):
        return rows

    # A strong observation may be discarded only when it rejoins a long bright
    # structure at the lower threshold. Never discard an independent fixture.
    matched = {}
    for row in rows:
        pos = centre + np.array([5 * row[0], -5 * row[1]])
        nearest = np.linalg.norm(points - pos, axis=1)
        i = int(nearest.argmin())
        if nearest[i] <= 2.5 and i not in matched:
            matched[i] = row
        elif labels[int(pos[1]), int(pos[0])] not in large:
            return rows
    if len(matched) < max(4, len(points) // 2, len(rows) - 1) or len(matched) == len(points):
        return rows
    # Use the dimensions of the strong lids. Low thresholds enlarge bright edges.
    dimensions = [r[2:] for r in matched.values()]
    if len({r[2] for r in dimensions}) != 1:
        return rows
    width, depth, angle = np.median(dimensions, axis=0).tolist()
    result = []
    for i, (x, y) in enumerate(points - centre):
        inferred = [round(float(x) * .2, 2), round(float(-y) * .2, 2), round(width, 2), round(depth, 2), angle]
        result.append(matched.get(i, inferred))
    return result


def _shadow_cluster(gray, level, dark, local, matched, missing):
    """Check for the same shadow shape continuing a row of measured equipment."""
    if len(missing) < 3:
        return []
    profiles = []
    for i in missing:
        x, y = dark[i].astype(int)
        patch = gray[y-5:y+6, x-5:x+6]
        if patch.shape != (11, 11):
            return []
        profile = np.maximum(level - 15 - patch, 0).ravel()
        norm = np.linalg.norm(profile)
        if not norm:
            return []
        profiles.append(profile / norm)
    similarity = np.asarray(profiles) @ np.asarray(profiles).T
    # Require agreement for every pair in the cluster, not a chain of weak matches.
    for mask in similarity > .9:
        if mask.sum() < 3 or np.min(similarity[mask][:, mask]) < .9:
            continue
        cluster = missing[mask]
        if np.max(np.linalg.norm(dark[cluster, None] - dark[cluster], axis=2)) > 35:
            continue
        for j in np.flatnonzero(matched.sum(axis=0) == 1):
            delta = local[cluster] - local[j]
            for step in delta:
                if not 9 <= np.linalg.norm(step) <= 30 or np.min(np.abs(step)) > 2:
                    continue
                if np.min(np.linalg.norm(delta / 2 - step, axis=1)) > 2:
                    continue
                return [(i, int(matched[:, j].argmax())) for i in cluster]
    return []


def _shadow_rows(rows, gray, inside, level, centre, axes):
    """Recover faint lids only where a repeated section and a local shadow agree."""
    shadows, _, _ = _patches(inside & (gray < level - 30))
    if not 6 <= len(shadows) <= 64:
        return []
    points = centre + np.asarray(rows)[:, :2] * [5, -5]
    dark = np.asarray(shadows)
    deltas = points[:, None] - dark
    distances = np.linalg.norm(deltas, axis=2)
    offsets = deltas[(distances >= 2.5) & (distances <= 8)]
    if len(offsets) < 5:
        return []
    # Learn the direction and length of the shadows from this roof alone.
    shift = np.median(offsets, axis=0)
    if np.linalg.norm(shift) < 2.5:
        return []
    residuals = np.linalg.norm(deltas - shift, axis=2)
    matched = residuals < 2.5
    matched[matched.sum(axis=1) > 1] = False
    support = matched.sum(axis=0) == 1
    if support.sum() < max(5, .65 * len(rows)):
        return []
    # The roof provides the repeat distance. Require the same displacement
    # along the long axis to align at least five independent pairs of shadows.
    local = dark @ axes.T
    vectors = local[:, None] - local
    along = vectors[(vectors[:, :, 0] > 25) & (np.abs(vectors[:, :, 1]) < 3)]
    result = []
    missing = np.flatnonzero(residuals.min(axis=0) > 7)
    for i in missing:
        choices = []
        for j in np.flatnonzero(support):
            vector = vectors[i, j]
            vector = vector if vector[0] > 0 else -vector
            if vector[0] < 25 or abs(vector[1]) > 3:
                continue
            group = along[np.linalg.norm(along - vector, axis=1) < 2.5]
            if len(group) < 5:
                continue
            k = int(matched[:, j].argmax())
            delta = np.median(group, axis=0) @ axes * np.sign(vectors[i, j, 0])
            proposal = points[k] + delta
            error = np.linalg.norm(proposal - (dark[i] + shift))
            if error < 2.5:
                choices.append((len(group), -error, k, proposal))
        if choices:
            _, _, k, proposal = max(choices, key=lambda a: a[:2])
            x, y = ((dark[i] + shift + proposal) / 2 - centre) * [.2, -.2]
            result.append([round(float(x), 2), round(float(y), 2), *rows[k][2:]])
    if not result:
        for i, k in _shadow_cluster(gray, level, dark, local, matched, missing):
            x, y = (dark[i] + shift - centre) * [.2, -.2]
            result.append([round(float(x), 2), round(float(y), 2), *rows[k][2:]])
    return result


def _wall_axis(roof):
    """Look for a shared pair of perpendicular wall directions on a bent block."""
    edges = np.diff(np.asarray(roof.exterior.coords), axis=0)
    lengths = np.linalg.norm(edges, axis=1)
    # Multiplying the angle by four makes opposite and perpendicular walls agree.
    angles = np.arctan2(edges[:, 1], edges[:, 0])
    direction = np.average(np.exp(4j * angles), weights=lengths)
    if abs(direction) < .98:
        return None
    angle = np.angle(direction) / 4
    return np.cos(angle), np.sin(angle)


def _confirmed_group(rows, gray, inside, level, centre):
    """Check compact lid shadows against the light direction on this roof."""
    if not 6 <= len(rows) <= 48:
        return []
    shadows, _, _ = _patches(inside & (gray < level - 37))
    if not 6 <= len(shadows) <= 64:
        return []
    points = centre + np.asarray(rows)[:, :2] * [5, -5]
    deltas = points[:, None] - np.asarray(shadows)
    distances = np.linalg.norm(deltas, axis=2)
    offsets = deltas[(distances >= 2.5) & (distances <= 9)]
    if len(offsets) < 6:
        return []
    shift = np.median(offsets, axis=0)
    if np.linalg.norm(shift) < 2.5:
        return []
    matched = np.linalg.norm(deltas - shift, axis=2) < 2.5
    matched[:, matched.sum(axis=0) != 1] = False
    group = [row for row, count in zip(rows, matched.sum(axis=1)) if count == 1]
    return group if len(group) >= max(6, .75 * len(rows)) else []


def _equipment(roof, rgb, median, outline):
    left, top, right, bottom = _window(roof)
    y, x = np.mgrid[top:bottom, left:right] + .5
    gray = rgb[top:bottom, left:right].mean(axis=2, dtype=np.float32)
    inside = contains_xy(roof.buffer(-4), x, y)
    level = float(median.mean())
    labels, _ = ndimage.label(inside & (gray > max(level + 34, 167)), structure=np.ones((3, 3)))
    frame = roof.minimum_rotated_rectangle
    bent = roof.area < .60 * frame.area
    if bent:
        axis = _wall_axis(roof)
        if axis is None:
            return [], "Ambiguous roof axes"
        u, v = axis
    else:
        edges = np.diff(np.asarray(frame.exterior.coords), axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        u, v = edges[lengths.argmax()] / lengths.max()
    axes = np.array([[u, v], [-v, u]])
    x0, y0, x1, y1 = roof.bounds
    rows = []
    for label, region in enumerate(ndimage.find_objects(labels), 1):
        mask = labels[region] == label
        count = int(mask.sum())
        if count < 15:
            continue
        if count > .04 * roof.area:
            return [], "Large bright area on the roof"
        if count > 150:
            continue
        points = np.column_stack((x[region][mask], y[region][mask])) @ axes.T
        spans = np.ptp(points, axis=0) + 1
        width, depth = float(spans.max()), float(spans.min())
        if width > 13 or depth < 2.8 or width > 3 * depth or count < .5 * width * depth:
            continue
        sy, sx = region
        zone = (slice(max(0, sy.start - 5), sy.stop + 3), slice(max(0, sx.start - 6), sx.stop + 3))
        if np.count_nonzero((gray[zone] < level - 37) & inside[zone]) < 5:
            continue
        a, b = axes[spans.argmax()]
        angle = (round(-degrees(atan2(b, a)), 1) + 90) % 180 - 90
        px, py = ((points.min(axis=0) + points.max(axis=0)) / 2) @ axes
        rows.append([round(float(px - (x0 + x1) / 2) * .2, 2), round(float((y0 + y1) / 2 - py) * .2, 2),
                     round(width * .2, 1), round(depth * .2, 1), round(angle, 1)])
    centre = np.array([(x0 + x1) / 2 - left, (y0 + y1) / 2 - top])
    if bent:
        group = _confirmed_group(rows, gray, inside, level, centre)
        layout, _ = _space(group, outline)
        if layout:
            return layout, "Perpendicular walls and consistent equipment shadows"
        return [], "Ambiguous roof axes"
    repeated = _repeated_layout(rows, gray, inside, level, centre, axes[0])
    if repeated is not rows:
        layout, _ = _space(repeated, outline)
        if layout:
            return layout, "Repeated sections with matching highlights and shadows"
    layout, reason = _space(rows, outline)
    if reason == "Isolated bright patch":
        # Drop a reflection only when its shadow disagrees with nearby equipment.
        # An isolated but independently supported lid still vetoes the layout.
        group = _confirmed_group(rows, gray, inside, level, centre)
        checked, _ = _space(group, outline)
        if checked:
            return checked, "Compact group with consistent equipment shadows"
    if layout:
        extra = _shadow_rows(layout, gray, inside, level, centre, axes)
        # A parapet can cast a similar shadow. Require a wider margin for
        # inferred positions and never extend a layout on a single dark spot.
        if extra:
            interior = outline.buffer(-2)
            extra = [row for row in extra if interior.contains(_rect(row)[1])]
        if len(extra) >= 2:
            extended, _ = _space(layout + extra, outline)
            if extended:
                return extended, "Repeated shadows aligned with measured equipment"
    return layout, reason


def _muted_lids(roof, rgb, median, rows):
    """Keep roof-toned lids distinct from bright ones, including merged highlights."""
    if not rows:
        return []
    left, top, right, bottom = roof.bounds
    east, north, width, depth, angle = np.asarray(rows, dtype=float).T[:, :, None]
    # Sample the central half of the lid in its own axes. Avoid the dark edges,
    # and keep pixel corners (projection) separate from pixel centres (SciPy).
    v, u = np.mgrid[-1:2, -1:2].reshape(2, 9) * .25
    cos_a, sin_a = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    x = (left + right) / 2 - .5 + 5 * (east + u * width * cos_a - v * depth * sin_a)
    y = (top + bottom) / 2 - .5 - 5 * (north + u * width * sin_a + v * depth * cos_a)
    samples = np.mean([ndimage.map_coordinates(c, [y, x], order=1) for c in np.moveaxis(rgb, 2, 0)], axis=0)
    diff = samples - np.mean(median)
    # Neither a bright patch nor the cast shadow by itself indicates a grey lid.
    muted = (np.count_nonzero(np.abs(diff) <= 23, axis=1) >= 6) & (diff.max(axis=1) < 34)
    return np.flatnonzero(muted).tolist()


def measure_roof(feature, pixels, rgb, *, origin_lat=54.7):
    """Match an outline in pixel-corner coordinates and return JSON-safe estimates.

    The image is north-up RGB uint8. The caller projects the WGS84 polygon into
    that image and supplies the latitude of the rendering scene's origin.
    """
    def reject(reason):
        return dict(status="rejected", reason=reason)

    if not isinstance(rgb, np.ndarray) or rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        return reject("Expected an RGB uint8 image")
    if not isinstance(pixels, Polygon) or pixels.is_empty or not pixels.is_valid or pixels.has_z:
        return reject("Invalid projected footprint")
    left, top, right, bottom = pixels.bounds
    height, width = rgb.shape[:2]
    if min(left, top, width - right, height - bottom) < 2:
        return reject("Partial image coverage")
    if not isinstance(feature, dict) or not isinstance(feature.get("properties"), dict):
        return reject("Missing building properties")
    props = feature["properties"]
    activity, fabric = props.get("activity") or {}, props.get("fabric") or {}
    if not isinstance(activity, dict) or not isinstance(fabric, dict):
        return reject("Invalid building properties")
    addresses = activity.get("addresses") or []
    if (not isinstance(addresses, list)
            or any(not isinstance(a, dict) or not isinstance(a.get("label"), str) for a in addresses)
            or len({a["label"] for a in addresses}) > 1):
        return reject("Ambiguous building address")
    floors = props.get("floors")
    if type(floors) is not int or not 1 <= floors <= 30:
        return reject("Missing or unsupported storey count")
    if props.get("roof_shape") not in (None, "flat") or fabric.get("roof") != "flat":
        return reject("Expected a flat roof")
    try:
        polygon = shape(feature["geometry"])
        if (not isinstance(polygon, Polygon) or polygon.is_empty or not polygon.is_valid
                or polygon.has_z or not -90 < origin_lat < 90):
            return reject("Invalid building footprint")
        west, south, east, north = polygon.bounds
        mx, my = 111320 * cos(radians(origin_lat)), 111132
        outline = affine_transform(polygon, (mx, 0, 0, my, -mx * (west + east) / 2, -my * (north + south) / 2))
        check = affine_transform(pixels, (.2, 0, 0, -.2, -.1 * (left + right), .1 * (top + bottom)))
        if outline.boundary.hausdorff_distance(check.boundary) > .5:
            return reject("Image scale or outline does not match the scene")
        limit = 16 + 6 * floors
        match = _alignment(pixels, rgb, limit)
        if not match:
            return reject("Not enough roof edge evidence")
        dx, dy, score, gap = match
        if max(abs(dx), abs(dy)) >= limit:
            return reject("Weak or ambiguous edge match")
        reason = "Aligned outline and dominant neutral surface"
        rim = None
        if score < .8 or gap < .1:
            # Keep the original edge position only when a second, distinctive
            # bright-rim match independently finds the same roof within 60 cm.
            rim = _alignment(pixels, rgb, limit, rim=True)
            if (not rim or rim[2] < .85 or rim[3] < .1 or dist((dx, dy), rim[:2]) > 3
                    or max(abs(rim[0]), abs(rim[1])) >= limit):
                return reject("Weak or ambiguous edge match")
            score, gap = rim[2:]
            reason = "Bright parapet agrees with roof edges and dominant neutral surface"
        if min(left + dx, top + dy, width - right - dx, height - bottom - dy) < 8:
            return reject("Aligned roof near image border")
        roof = translate(pixels, dx, dy)
        surface = _surface(roof, rgb)
        if not surface:
            return reject("Mixed roof surface or insufficient neutral pixels")
        median, share = surface
        # Reduce the blue cast of a neutral surface without erasing its entire tint.
        corrected = median - np.rint(.75 * (median - median.mean())).astype(int)
        color = "#" + "".join(f"{channel:02x}" for channel in corrected)
        fixtures, fixture_reason = _equipment(roof, rgb, median, outline)
        if rim and fixtures:
            # The two positions can differ by up to 60 cm. Leave that much
            # extra clearance beyond the ordinary 40 cm parapet margin.
            inner = outline.buffer(-1)
            if not all(inner.contains(_rect(row)[1]) for row in fixtures):
                fixtures, fixture_reason = [], "Equipment too close to the fitted parapet"
        reading = dict(status="accepted", reason=reason,
                       offset_px=[dx, dy], score=round(score, 3), gap=round(gap, 3), share=share,
                       median_rgb=median.tolist(), color=color, fixtures=fixtures, fixture_reason=fixture_reason)
        muted = _muted_lids(roof, rgb, median, fixtures)
        if muted:
            reading["muted_lids"] = muted
        return reading
    except (GEOSException, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return reject("Invalid geometry or image data")
