"""Vilnius adapters for UETK, the navigation authority and the published summer ferry feed."""

import csv
import io
import json
import zipfile

from pyproj import Transformer
from shapely import STRtree, transform, unary_union
from shapely.geometry import LineString, Point, mapping, shape
from shapely.ops import nearest_points

from .buildings import TO_METRIC
from .hydrography import clip_channel, parts

TO_GEO = Transformer.from_crs(3346, 4326, always_xy=True).transform


def metric(g):
    return transform(g, TO_METRIC, interleaved=False)


def geographic(g):
    return transform(g, TO_GEO, interleaved=False)


def registry(context, spec, boundary, features):
    bbox = ",".join(map(str, spec["registry_bbox_3346"]))
    counts = {}
    for table, role in (("upes", "channel"), ("ezerai_tvenkiniai", "surface")):
        url = (spec["registry"] + "?SERVICE=WFS&VERSION=1.0.0&REQUEST=GetFeature&TYPENAME=" + table
               + "&OUTPUTFORMAT=GeoJSON&SRSNAME=EPSG:4326&BBOX=" + bbox + ",EPSG:3346")
        rows = json.loads(context.fetch("vilnius-water/"+table+".json", url).read_bytes())["features"]
        entries = []
        for row in rows:
            g = shape(row["geometry"])
            if g.intersects(boundary):
                entries.append((metric(g.intersection(boundary)), row["properties"]))
        buffered = [g.buffer(14) for g, _ in entries]
        tree = STRtree(buffered)
        matched = set()
        for f in features:
            p = f["properties"]
            if p["role"] != role:
                continue
            g = metric(shape(f["geometry"]))
            measure = "length" if role == "channel" else "area"
            hits = []
            for index in tree.query(g):
                attrs = entries[index][1]
                name = attrs.get("pavadinimas")
                if role == "channel" and name and p.get("name") and name.casefold() != p["name"].casefold():
                    continue
                ratio = getattr(g.intersection(buffered[index]), measure) / max(.001, getattr(g, measure))
                # Reciprocal area coverage also identifies abbreviated lake names.
                if role == "surface" and entries[index][0].area > g.buffer(14).intersection(entries[index][0]).area / .75:
                    continue
                if ratio >= .8:
                    hits.append(index)
            if len(hits) == 1:
                attrs = entries[hits[0]][1]
                p["registryId"] = attrs.get("kadastro_id")
                p["registryName"] = attrs.get("pavadinimas")
                p["registryCategory"] = attrs.get("kategorija")
                p["registryLayer"] = table
                if p["waterType"] == "unclassified" and role == "surface":
                    title = (p["registryName"] or "").casefold()
                    if "ežeras" in title or "tvenkinys" in title:
                        p["waterType"] = "lake" if "ežeras" in title else "reservoir"
                        p["typeEvidence"] = "Derived from matched UETK name"
                        p["flow"] = "still"
                p["name"] = p.get("name") or p["registryName"]
                matched.add(hits[0])
        counts[table] = dict(inBounds=len(entries), matched=len(matched), unmatched=len(entries)-len(matched))
    return counts


def summer_trip(path, route_id):
    with zipfile.ZipFile(path) as z:
        def rows(table):
            with z.open(table+".txt") as raw:
                yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig"))
        route = next(r for r in rows("routes") if r["route_id"] == route_id and r["route_type"] == "4")
        trip = next(r for r in rows("trips") if r["route_id"] == route_id and r["direction_id"] == "0")
        points = sorted((int(r["shape_pt_sequence"]), float(r["shape_pt_lon"]), float(r["shape_pt_lat"]))
                        for r in rows("shapes") if r["shape_id"] == trip["shape_id"])
        order = sorted((int(r["stop_sequence"]), r["stop_id"]) for r in rows("stop_times") if r["trip_id"] == trip["trip_id"])
        stops = {r["stop_id"]: r for r in rows("stops")}
        return route["route_short_name"], LineString([p[1:] for p in points]), [stops[key] for _, key in order]


def enrich(context, layer, boundary):
    spec = json.loads(context.reference(context.config["water_file"]).read_text())
    features = layer["features"]
    layer["registryCoverage"] = registry(context, spec, boundary, features)
    layer["appearance"] = spec["appearance"]
    feed = context.fetch("vilnius-water/summer-2026-06-04.zip", spec["summer_feed"])
    route, line, stops = summer_trip(feed, spec["route_id"])
    layer["scenarioDate"] = spec["service_date"]
    signs = json.loads(context.fetch("vilnius-water/navigation-signs.json", spec["navigation_signs"]).read_bytes())
    layer["navigationSignCount"] = sum(boundary.covers(shape(f["geometry"])) for f in signs["features"])
    refs = [
        dict(name="Lithuanian water cadastre (UETK)", url=spec["registry"], license="Public WFS, EPSG:3346 to EPSG:4326. Redistribution terms unverified."),
        dict(name="JUDU summer river service", url=spec["operator"], license="Service description, 2026 season."),
        dict(name="JUDU summer GTFS via Mobility Database", url=spec["summer_feed"], license="Dated operator feed, WGS84. Redistribution terms unverified."),
        dict(name="VVKD Vilnius navigation map", url=spec["navigation_map"], license="Navigation reference. Sign positions checked against the public map."),
    ]
    if not boundary.intersects(line):
        return refs
    wet = unary_union([metric(shape(f["geometry"])) for f in features if f["properties"]["role"] == "surface"
                       and f["properties"]["waterType"] == "river" and f["properties"].get("name") in {None,spec["river"]}])
    if wet.is_empty:
        return refs
    # Keep the hull inside the mapped shoreline, including GTFS vertices on boarding ramps.
    safe = wet.buffer(-4.5)
    if safe.is_empty:
        return refs
    route_props = dict(kind="water", role="route", name=route+" · "+spec["river"], waterType="passenger route",
                       navigation="Seasonal passenger service", sourceUrl=spec["operator"], date=spec["service_date"],
                       evidence="Published GTFS shape adjusted to mapped open water", navigationSource=spec["navigation_map"])
    reach_in_bounds = metric(line.intersection(boundary))
    layer["routeSignCount"] = sum(metric(shape(f["geometry"])).distance(reach_in_bounds) < 150
                                 for f in signs["features"] if boundary.covers(shape(f["geometry"])))
    full = metric(line)
    length = round(full.length, 2)
    start = round(full.project(metric(Point(spec["start_near"]))), 2)
    layer["view"] = spec.get("view")
    tracks = []
    for part in clip_channel(line, boundary):
        local = metric(part).segmentize(6)
        pts = [pt if safe.covers(pt) else nearest_points(pt, safe)[1] for pt in map(Point, local.coords)]
        # Keep components separate if a changed shoreline or an island breaks a segment.
        clipped = LineString([pt.coords[0] for pt in pts]).intersection(wet)
        for track in parts(clipped, "LineString"):
            if track.length < 5:
                continue
            coords = geographic(track.simplify(.15)).coords
            track = geographic(track) if not wet.covers(metric(LineString(coords))) else LineString(coords)
            tracks.append(track)
    reach = unary_union([metric(t) for t in tracks])
    for f in features:
        p = f["properties"]
        if p["role"] == "surface" and p["waterType"] == "river" and metric(shape(f["geometry"])).intersects(reach):
            p["navigation"] = "Contains a documented seasonal passenger route"
            p["navigationSource"] = spec["navigation_map"]
    for i, track in enumerate(tracks):
        features.append(dict(type="Feature", id=f"{spec['route_id']}-{i}", geometry=mapping(track),
                             properties=dict(route_props, hydroId=spec["route_id"], routeLengthM=length, startM=start,
                                             fromM=full.project(metric(Point(track.coords[0]))),
                                             toM=full.project(metric(Point(track.coords[-1]))))))
    if tracks:
        track = unary_union([metric(t) for t in tracks])
        for s in stops:
            position = Point(float(s["stop_lon"]), float(s["stop_lat"]))
            if not boundary.covers(position):
                continue
            target = nearest_points(metric(position), track)[1]
            if metric(position).distance(target) > 85:
                continue
            bank = nearest_points(target, wet.boundary)[1]
            # The boarding point and the vessel centre occupy different parts of the berth.
            toward = LineString([target.coords[0], bank.coords[0]])
            pontoon = toward.interpolate(min(4, toward.length))
            fid = "ferry-stop-"+s["stop_id"]
            features.append(dict(type="Feature", id=fid, geometry=mapping(geographic(pontoon)),
                                 properties=dict(route_props, hydroId=fid, role="pier", name=s["stop_name"],
                                                 waterType="passenger pier", boardingPosition=list(position.coords[0]),
                                                 evidence="GTFS boarding point; pontoon position estimated on the water")))
    return refs
