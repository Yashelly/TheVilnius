"""Build the public geographic layers and the local ground elevation grid."""

import json

from shapely import STRtree, get_parts, transform, unary_union
from shapely.geometry import LineString, Point, shape

from .buildings import TO_METRIC
from .area_controls import add_area_controls
from .geography_lidar import build_terrain
from .geography_osm import OSM_SOURCE, build_vectors


def inherit_plaza_paving(features):
    """Mark portions of walking centerlines which share a mapped plaza surface."""
    plazas = [shape(f["geometry"]) for f in features
              if f["properties"]["kind"] == "plaza" and f["properties"].get("surface") == "paving_stones"]
    if not plazas:
        return
    index = STRtree(plazas)
    for feature in features:
        p = feature["properties"]
        if (p["kind"] != "path" or p.get("highway") not in {"footway", "path", "pedestrian"}
                or p.get("footway") == "crossing" or p.get("bridge") or p.get("tunnel")
                or p.get("indoor") or str(p.get("layer") or 0) != "0"
                or p.get("segregated") == "yes" or p.get("foot") == "no"
                or ((p.get("footSurface") or p.get("surface")) not in {None, "paving_stones", "paved"}
                    and not p.get("estimatedPlazaOverlay"))
                or feature["geometry"]["type"] != "LineString"):
            continue
        path = shape(feature["geometry"])
        candidates = index.query(path, predicate="intersects")
        if not len(candidates):
            continue
        area = transform(unary_union([plazas[i] for i in candidates]), TO_METRIC, interleaved=False)
        path = transform(path, TO_METRIC, interleaved=False)
        spans = []
        offset = 0
        for a, b in zip(path.coords, list(path.coords)[1:]):
            edge = LineString([a, b])
            for part in get_parts(edge.intersection(area)):
                if part.geom_type == "LineString" and part.length > 0.01:
                    ends = [offset + edge.project(Point(pt)) for pt in (part.coords[0], part.coords[-1])]
                    spans.append(sorted(ends))
            offset += edge.length
        merged = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1] + 0.01:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        if merged:
            p["plazaPavingSpans"] = [[round(a / path.length, 7), round(b / path.length, 7)]
                                     for a, b in merged]


def build_geography(context, surface_path=None):
    features, vector_metrics = build_vectors(context)
    if context.config.get("terrain_source") == "skadi":
        from .geography_skadi import build_skadi_terrain
        terrain, elevation_metrics = build_skadi_terrain(
            context, seam_blend_m=context.config.get("terrain_seam_blend_m"))
    else:
        terrain, elevation_metrics = build_terrain(context, surface_path)
    metrics = {**vector_metrics, **elevation_metrics}
    metrics["sources"] = [OSM_SOURCE, *elevation_metrics["sources"]]
    if paving_file := context.config.get("paving_file"):
        paving = json.loads(context.reference(paving_file).read_text())
        lane_ways = set(paving["light_sett_cycle_lane_ways"])
        for feature in features["features"]:
            props = feature["properties"]
            osm_id = str(props.get("osmId"))
            if props["kind"] == "plaza" and props.get("osmType") == "relation" and osm_id in paving["plazas"]:
                props["pavingFinish"] = paving["plazas"][osm_id]
            if props["kind"] == "road" and props.get("osmType") == "way" and osm_id in lane_ways:
                props["laneFinish"] = "light-granite-setts"
        metrics["sources"].extend(paving["sources"])
    if overlay_file := context.config.get("geographic_overlays_file"):
        overlay = json.loads(context.reference(overlay_file).read_text())
        features["features"].extend(overlay["features"])
        metrics["sources"].extend(overlay.get("sources", []))
        path_ids = set(overlay.get("plaza_path_osm_ids", []))
        for feature in features["features"]:
            if feature["properties"].get("osmId") in path_ids:
                feature["properties"]["estimatedPlazaOverlay"] = True
    inherit_plaza_paving(features["features"])
    # Parcel-only overlays participate in path clipping but do not create a second ground mesh.
    features["features"] = [feature for feature in features["features"]
                            if not feature["properties"].get("parcelCover")]
    if context.config.get("traffic_controls_file"):
        add_area_controls(context, features["features"], metrics)
    if context.config.get("transport_stops_file"):
        from collections import Counter
        from shapely.geometry import box
        from .transport_stops import coverage, load_stops, replace_platforms
        stops, references = load_stops(context, box(*context.bbox))
        replace_platforms(features["features"], stops)
        metrics["transportStops"] = coverage(stops)
        metrics["vectorCounts"] = dict(Counter(f["properties"]["kind"] for f in features["features"]))
        metrics["sources"].extend(references)
    return features, terrain, metrics
