# SPDX-License-Identifier: GPL-3.0-or-later
"""Read residential entrances directly linked to requested building ways in a local OSM extract."""

from collections import defaultdict
import re

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon


_WAY_ID = re.compile(r"building-osm-way-([1-9][0-9]{0,18})")
_BUILDINGS = {"apartments", "residential", "yes"}
_ENTRANCES = {"yes", "main", "staircase"}
_PUBLIC = {None, "yes", "public", "permissive", "designated"}


def _ground(tags):
    return (tags.get("level") in (None, "0") and tags.get("layer") in (None, "0")
            and tags.get("location") not in ("underground", "overground", "roof")
            and all(tags.get(k) in (None, "no") for k in ("tunnel", "bridge", "indoor")))


def read_walk_obstacles(path):
    """Keep local geometry for barriers and street furniture missing from render layers."""
    import osmium

    obstacles = []
    kinds = ("barrier", "railway", "waterway", "water", "natural", "amenity", "leisure", "power")
    objects = osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations("flex_mem")
    for obj in objects.with_filter(osmium.filter.KeyFilter(*kinds)):
        tags = obj.tags
        if not _ground(tags):
            continue
        area = ("water" in tags or tags.get("natural") in ("water", "wetland")
                or tags.get("leisure") in ("pitch", "playground", "swimming_pool")
                or tags.get("power") == "substation"
                or tags.get("amenity") in ("recycling", "waste_basket", "waste_disposal", "bench",
                                           "bicycle_parking", "fountain"))
        if not (area or tags.get("barrier") not in (None, "no", "entrance", "opening")
                or tags.get("railway") in ("rail", "tram", "light_rail", "narrow_gauge")
                or tags.get("waterway") in ("river", "canal", "stream", "ditch", "drain")
                or tags.get("power") in ("pole", "tower", "transformer")):
            continue
        if obj.is_node():
            if obj.location.valid():
                obstacles.append(Point(obj.location.lon, obj.location.lat))
        elif obj.is_way() and len(obj.nodes) >= 2 and all(n.location.valid() for n in obj.nodes):
            coords = [(n.lon, n.lat) for n in obj.nodes]
            if (area or tags.get("area") == "yes") and len(coords) >= 4 and obj.is_closed():
                polygon = Polygon(coords)
                obstacles.append(polygon if polygon.is_valid else polygon.buffer(0))
            else:
                obstacles.append(LineString(coords))
    return STRtree(obstacles)


def _kind(tags):
    """Keep only the entrance class. Never copy labels, contact details or flat numbers."""
    kind = tags.get("entrance")
    if kind is not None and kind not in _ENTRANCES:
        return None
    if (not _ground(tags) or any(k in tags for k in ("shop", "office", "amenity", "craft", "tourism",
                                                    "service", "barrier", "highway"))
            or tags.get("door") in ("no", "emergency", "service", "exit")
            or tags.get("emergency") not in (None, "no") or tags.get("foot") not in _PUBLIC):
        return None
    # Private stairwells are still physical entrances to the apartments.
    residential = kind == "staircase" or (kind is not None and tags.get("addr:flats"))
    if tags.get("access") not in _PUBLIC and not (tags.get("access") == "private" and residential):
        return None
    return kind or "approach"


def _connections(path, tracker, owners):
    """Count all incident highways, including the other half of a through passage."""
    import osmium

    links = defaultdict(list)
    blocked = set()
    for way in osmium.FileProcessor(str(path), osmium.osm.WAY).with_filter(tracker.contains_filter()):
        tags = way.tags
        refs = [n.ref for n in way.nodes]
        if tags.get("building") not in (None, "no"):
            blocked.update(ref for ref in refs if ref in owners and owners[ref] != way.id)
        if tags.get("tunnel") not in (None, "no"):
            blocked.update(refs)
        if "highway" not in tags:
            continue
        public = (tags["highway"] in ("footway", "steps") and _ground(tags)
                  and tags.get("access") in _PUBLIC and tags.get("foot") in _PUBLIC
                  and tags.get("area") != "yes" and not way.is_closed() and len(refs) >= 2)
        for i, ref in enumerate(refs):
            if ref in owners:
                # Only a true endpoint has a single neighbouring node.
                other = None
                if public and i in (0, len(refs) - 1):
                    other = refs[1] if i == 0 else refs[-2]
                links[ref].append(other)
    return links, blocked


def read_entrances(path, building_ids, *, verified_only=False):
    """Return one list per requested OSM way. An approach is an estimate.

    The timestamp is the node edit date in UTC, blank for undated extracts.
    Connected means a sole public footway or stair ends at the outside wall.
    Only then does approach_from give the adjacent exterior node's [lon, lat].
    With verified_only, omit absent or incomplete outlines so missing coverage
    cannot be mistaken for an apartment block with no mapped entrances.
    """
    wanted = {}
    for key in building_ids:
        match = _WAY_ID.fullmatch(key) if isinstance(key, str) else None
        if match and int(match[1]) < 2**63:
            wanted[int(match[1])] = key
    if not wanted:
        return {}
    import osmium

    result = {key: [] for key in sorted(wanted.values())}
    outlines, owners = {}, {}
    tracker = osmium.IdTracker()
    for way in osmium.FileProcessor(str(path), osmium.osm.WAY).with_filter(osmium.filter.IdFilter(wanted.keys())):
        if not way.is_closed() or len(way.nodes) < 4 or way.tags.get("building") not in _BUILDINGS:
            continue
        refs = [node.ref for node in way.nodes]
        outlines[way.id] = refs
        owners.update(dict.fromkeys(refs, way.id))
        tracker.add_references(way)
    if not outlines:
        return {} if verified_only else result

    # A second native filter sees only ways sharing a requested node. This
    # catches ownership by unrequested buildings as well as adjacent paths.
    links, blocked = _connections(path, tracker, owners)
    required = set(owners)
    required.update(n for neighbors in links.values() for n in neighbors if n is not None)
    points, entries = {}, {}
    for node in osmium.FileProcessor(str(path), osmium.osm.NODE).with_filter(osmium.filter.IdFilter(required)):
        ref = node.id
        if not node.location.valid():
            continue
        points[ref] = node.location.lon, node.location.lat
        if ref not in owners or ref in blocked or ("entrance" not in node.tags and ref not in links):
            continue
        kind = _kind(node.tags)
        if kind:
            stamp = node.timestamp
            entries[ref] = dict(node=ref, lon=points[ref][0], lat=points[ref][1], kind=kind,
                                flats=bool(node.tags.get("addr:flats")),
                                timestamp=stamp.isoformat().replace("+00:00", "Z") if stamp.timestamp() else "")

    polygons = {}
    for ref, row in sorted(entries.items()):
        owner = owners[ref]
        neighbors = links.get(ref, [])
        connected = False
        if len(neighbors) == 1 and neighbors[0] in points:
            if owner not in polygons and all(i in points for i in outlines[owner]):
                polygons[owner] = Polygon([points[i] for i in outlines[owner]])
            outline = polygons.get(owner)
            if outline is not None and outline.is_valid:
                segment = LineString([points[ref], points[neighbors[0]]])
                connected = segment.length > 0 and outline.intersection(segment).equals(Point(points[ref]))
                if connected:
                    row["approach_from"] = list(points[neighbors[0]])
        if row["kind"] != "approach" or connected:
            result[wanted[owner]].append(dict(row, connected=connected))
    if verified_only:
        return {wanted[key]: result[wanted[key]] for key, refs in sorted(outlines.items())
                if all(ref in points for ref in refs)}
    return result
