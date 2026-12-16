"""Reconcile open building footprints with registry and landmark evidence."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from subprocess import CalledProcessError
from urllib.parse import urlencode
from zipfile import ZipFile

from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import MultiPolygon, Point, Polygon, box, mapping, shape
from shapely.geometry.polygon import orient
from shapely.strtree import STRtree

from .buildings_osm import OSM_BUILDING_SOURCE, match_osm_building_attributes

GRPK = "Lithuanian Georeferenced Base Cadastre (GRPK)"
GRPK_CATALOG = "https://data.gov.lt/datasets/1302/?resource_version=1684"
GRPK_LAYER = "https://www.geoportal.lt/arcgis/rest/services/NZT/GRPK/MapServer/22"
REGISTRY = "Lithuanian Centre of Registers (Vilnius building register points)"
REGISTRY_CATALOG = "https://data.gov.lt/datasets/2838/?resource_version=1443"
REGISTRY_ZIP = "https://data.gov.lt/datasets/2838/distribution/16085/download/"
MUNICIPAL_LAYER = (
    "https://gis.vplanas.lt/arcgis/rest/services/Baziniai_zemelapiai/"
    "Vilnius_basemap_dark_calibrated/MapServer/22"
)
KVR_LAYER = "https://www.geoportal.lt/mapproxy/kpd_kvr/MapServer/1"
TO_METRIC = Transformer.from_crs(4326, 3346, always_xy=True).transform
TO_WGS84 = Transformer.from_crs(3346, 4326, always_xy=True).transform
PAGE_SIZE = 1000


def _cached_query(context, key, layer, params):
    url = f"{layer}/query?{urlencode(params)}"
    suffix = sha256(url.encode("ascii")).hexdigest()[:16]
    with context.fetch(f"buildings/{key}-{suffix}.json", url).open(encoding="utf-8") as file:
        payload = json.load(file)
    if "error" in payload:
        raise ValueError(f"{key}: {payload['error'].get('message', 'GIS query failed')}")
    return payload


def _envelope(bbox):
    return {
        "geometry": ",".join(str(value) for value in bbox),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
    }


def _layer_features(context, key, layer, fields, out_format):
    params = {"where": "1=1", **_envelope(context.bbox)}
    id_data = _cached_query(context, f"{key}-ids", layer, {**params, "f": "json", "returnIdsOnly": "true"})
    source_ids = set(id_data["objectIds"] or ())
    features = {}
    for offset in range(0, len(source_ids), PAGE_SIZE):
        page = _cached_query(
            context, f"{key}-page-{offset}", layer,
            {
                **params, "f": out_format, "outSR": 3346, "outFields": fields,
                "returnGeometry": "true", "returnZ": "false", "returnM": "false",
                "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": PAGE_SIZE,
            },
        )
        for feature in page["features"]:
            attributes = feature["attributes"] if out_format == "json" else feature["properties"]
            features[attributes["OBJECTID"]] = (feature.get("geometry"), attributes)
    if set(features) != source_ids:
        raise ValueError(f"{key}: query pages do not match {len(source_ids)} reported object IDs")
    return [features[object_id] for object_id in sorted(source_ids)]


def _polygon_parts(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type in {"MultiPolygon", "GeometryCollection"}:
        return [part for child in geometry.geoms for part in _polygon_parts(child)]
    return []


def _as_polygon(geometry):
    parts = _polygon_parts(make_valid(geometry))
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    return MultiPolygon(parts)


def _esri_polygon(geometry):
    outlines = []
    holes = []
    for ring in geometry.get("rings", []):
        if len(ring) < 4:
            continue
        polygon = Polygon(ring)
        (holes if polygon.exterior.is_ccw else outlines).append(polygon)
    # ArcGIS identifies exterior rings by clockwise orientation.
    interiors = defaultdict(list)
    for hole in holes:
        owners = [
            (outline.area, index) for index, outline in enumerate(outlines)
            if outline.area > hole.area and outline.covers(hole.representative_point())
        ]
        if owners:
            interiors[min(owners)[1]].append(hole.exterior.coords)
    if not outlines:
        return None
    polygons = [Polygon(outline.exterior.coords, interiors[index]) for index, outline in enumerate(outlines)]
    return _as_polygon(MultiPolygon(polygons))


def _registry_matches(context, tree, window):
    path = context.fetch("buildings/registru-centras-vilnius-points.zip", REGISTRY_ZIP)
    matches = defaultdict(list)
    observations = 0
    ambiguous = 0
    source_date = None
    west, south, east, north = window.bounds
    with ZipFile(path) as archive:
        members = [name for name in archive.namelist() if name.lower().endswith(".json")]
        if len(members) != 1:
            raise ValueError("The Vilnius register archive should contain one GeoJSON file")
        with archive.open(members[0]) as source:
            data = json.load(source)
        crs = data.get("crs", {}).get("properties", {}).get("name", "")
        if not crs.endswith(":3346"):
            raise ValueError("Vilnius registry points did not declare EPSG:3346")
        for feature in data["features"]:
            geometry = feature.get("geometry") or {}
            if geometry.get("type") != "Point":
                raise ValueError("The Vilnius register export contains a non-point feature")
            x, y = geometry["coordinates"][:2]
            if not (west <= x <= east and south <= y <= north):
                continue
            point = Point(x, y)
            if not window.covers(point):
                continue
            observations += 1
            properties = feature["properties"]
            source_date = max(source_date or "", properties.get("formavimo_data") or "")
            floors = properties.get("aukstu_skaicius")
            if not isinstance(floors, int) or not 1 <= floors <= 100:
                continue
            candidates = tree.query(point, predicate="within")
            if len(candidates) == 1:
                matches[int(candidates[0])].append(floors)
            elif len(candidates):
                ambiguous += 1
    agreed = {index: values[0] for index, values in matches.items() if len(set(values)) == 1}
    return agreed, {
        "archive_geometry_type": "Point",
        "archive_date": source_date or None,
        "points_in_area": observations,
        "footprints_with_agreeing_storeys": len(agreed),
        "footprints_with_conflicting_storeys": len(matches) - len(agreed),
        "ambiguous_containing_footprints": ambiguous,
    }


def _municipal_research(context, footprints, tree):
    candidates = _layer_features(
        context, "municipal", MUNICIPAL_LAYER, "OBJECTID,Aukstai,Aukstis,Stogas", "geojson"
    )
    best_by_footprint = {}
    matched_rows = 0
    for geometry, attrs in candidates:
        if not geometry:
            continue
        data = _as_polygon(shape(geometry))
        if data is None:
            continue
        overlaps = []
        for index in tree.query(data, predicate="intersects"):
            other = footprints[index]
            intersection = data.intersection(other).area
            union = data.area + other.area - intersection
            if union > 0 and intersection / union >= 0.60:
                overlaps.append((intersection / union, int(index)))
        if len(overlaps) == 1:
            score, index = overlaps[0]
            matched_rows += 1
            previous = best_by_footprint.get(index)
            if previous is None or score > previous[0]:
                best_by_footprint[index] = (score, attrs)
    return {
        "rows": len(candidates),
        "rows_with_storeys": sum(bool(attrs["Aukstai"] and attrs["Aukstai"] > 0) for _, attrs in candidates),
        "rows_with_height": sum(bool(attrs["Aukstis"] and attrs["Aukstis"] > 0) for _, attrs in candidates),
        "rows_with_roof": sum(bool(attrs["Stogas"] and attrs["Stogas"] not in {"nt", "-"}) for _, attrs in candidates),
        "rows_with_unique_match": matched_rows,
        "matched_footprints": len(best_by_footprint),
        "matched_footprints_with_height": sum(
            bool(attrs["Aukstis"] and attrs["Aukstis"] > 0) for _, attrs in best_by_footprint.values()
        ),
        "license_use": "Coverage analysis only. Municipal release terms were not established.",
    }


def _landmark_matches(configured, window, attributes, tree):
    matches = {}
    outcomes = []
    for landmark in configured:
        point = Point(*TO_METRIC(*landmark["location"]))
        if not window.covers(point):
            continue
        candidates = tree.query(point, predicate="within")
        outcome = {
            "name": landmark["name"],
            "reference_url": landmark["url"],
            "official_height_m": landmark.get("height_m") if landmark.get("height_status", "Observed") == "Observed" else None,
            "heritage_complex_code": landmark.get("heritage_code"),
        }
        if landmark.get("expected_source_id"):
            expected = landmark["expected_source_id"].lower()
            candidates = [
                index for index in candidates
                if (attributes[index]["TOP_ID"] or "").lower() == expected
            ]
        if len(candidates) == 1 and int(candidates[0]) not in matches:
            matches[int(candidates[0])] = (landmark, outcome)
        else:
            outcome["footprint_match"] = "No unique footprint contains the reference point."
        outcomes.append(outcome)
    return matches, outcomes


def _estimated_height(area, feature_class):
    if feature_class == "pa23" or area < 28:
        return 3.2, "Garage or small-footprint massing rule"
    if area < 115:
        return 6.4, "Small-footprint massing rule"
    if area < 430:
        return 9.6, "Medium-footprint massing rule"
    return 12.8, "Large-footprint massing rule"


def _geojson_geometry(polygon):
    geometry = transform(polygon, TO_WGS84, interleaved=False)
    if geometry.geom_type == "Polygon":
        return mapping(orient(geometry, sign=1.0))
    return mapping(MultiPolygon([orient(part, sign=1.0) for part in geometry.geoms]))


def build_buildings(context):
    """Return WGS84 GeoJSON and evidence metrics for the requested area."""
    window = transform(box(*context.bbox), TO_METRIC, interleaved=False)
    rows = _layer_features(context, "grpk", GRPK_LAYER, "OBJECTID,TOP_ID,GKODAS", "json")
    footprints = []
    attributes = []
    invalid = 0
    for geometry, attrs in rows:
        footprint = _esri_polygon(geometry or {})
        if footprint is None or footprint.area < 4:
            invalid += 1
            continue
        if footprint.intersects(window):
            footprints.append(footprint)
            attributes.append(attrs)
    tree = STRtree(footprints)
    floors_by_index, registry_stats = _registry_matches(context, tree, window)
    try:
        municipal = _municipal_research(context, footprints, tree)
    except (OSError, ValueError, RuntimeError, CalledProcessError) as error:
        municipal = {"error": str(error), "license_use": "Coverage analysis only."}
    osm, osm_metrics = match_osm_building_attributes(context, footprints, tree, TO_METRIC)
    configuration_file = context.config.get("building_landmarks_file")
    definitions = []
    if configuration_file:
        definitions = json.loads(context.reference(configuration_file).read_text(encoding="utf-8"))
    landmarks, outcomes = _landmark_matches(definitions, window, attributes, tree)

    features = []
    subsurface = context.config.get("subsurface_grpk", {})
    excluded = []
    for index, (footprint, attrs) in enumerate(zip(footprints, attributes, strict=True)):
        source_id = attrs["TOP_ID"] or f"oid-{attrs['OBJECTID']}"
        building_id = f"building-grpk-{source_id.lower()}"
        if review := subsurface.get(source_id.lower()):
            excluded.append(dict(id=building_id, area_m2=round(footprint.area, 1), **review))
            continue
        floors = floors_by_index.get(index)
        floors_source = REGISTRY if floors is not None else None
        height, method = _estimated_height(footprint.area, attrs["GKODAS"])
        status, height_source = "Synthetic", "Pilot massing rules"
        if floors is not None:
            height = floors * 3.2
            method = "Unique registry footprint match with 3.2 m per registered storey"
            status, height_source = "Estimated", REGISTRY

        name, roof_shape, roof_source = None, None, None
        osm_source_url = None
        if index in osm:
            osm_facts = osm[index]
            osm_source_url = osm_facts["url"]
            name = osm_facts["activity"].get("name") or osm_facts["activity"].get("name:en")
            if floors is None and osm_facts["floors"] is not None:
                floors = osm_facts["floors"]
                floors_source = osm_source_url
                height, method = floors * 3.2, "Matched OSM storeys multiplied by 3.2 m"
                status, height_source = "Estimated", osm_source_url
            if osm_facts["height_m"] is not None:
                height, method = osm_facts["height_m"], "Matched OSM height tag with unverified measurement method"
                status, height_source = "Estimated", osm_source_url
            roof_shape = osm_facts["roof_shape"]
            if roof_shape:
                roof_source = osm_source_url
        if index in landmarks:
            landmark, outcome = landmarks[index]
            name = landmark["name"]
            if landmark.get("height_m") is not None:
                height, method = landmark["height_m"], landmark["height_method"]
                status, height_source = landmark.get("height_status", "Observed"), landmark["url"]
            if landmark.get("floors") is not None:
                floors = landmark["floors"]
                floors_source = landmark["url"]
            if landmark.get("roof_shape"):
                roof_shape = landmark["roof_shape"]
                roof_source = landmark["roof_url"]
            outcome.update(
                footprint_match=building_id, final_height_m=round(height, 1), height_status=status,
                roof_shape=roof_shape, roof_source=roof_source, height_source=height_source,
            )
        props = {
            "name": name, "height_m": round(height, 1), "height_status": status,
            "height_method": method, "roof_shape": roof_shape,
            "footprint_source": GRPK, "height_source": height_source,
        }
        props["footprint_area_m2"] = round(footprint.area, 1)
        if index in osm:
            props.update(_activity_tags=osm[index]["activity"], _activity_date=osm[index]["date"])
            props["building_type"] = osm[index]["building_type"]
            if finish := osm[index]["finish"]:
                props["finish"] = dict(finish, source=osm_source_url)
        if index in landmarks and landmarks[index][0].get("wall_material"):
            # A sourced wall material (e.g. glass on a residential tower) overrides the district fabric rule.
            props["finish"] = dict(props.get("finish", {}), wall_material=landmarks[index][0]["wall_material"],
                                   source=landmarks[index][0]["url"])
        if floors is not None:
            props["floors"] = floors
            props["floors_source"] = floors_source
        if roof_source is not None:
            props["roof_source"] = roof_source
        if osm_source_url is not None:
            props["osm_attribute_reference"] = osm_source_url
        features.append(
            {"type": "Feature", "id": building_id, "properties": props, "geometry": _geojson_geometry(footprint)}
        )

    features.sort(key=lambda feature: feature["id"])
    if len({feature["id"] for feature in features}) != len(features):
        raise ValueError("The GRPK layer contains duplicate building source IDs")
    sources = [
        {"name": GRPK, "url": GRPK_CATALOG, "license": "CC BY 4.0", "endpoint": GRPK_LAYER},
        {"name": REGISTRY, "url": REGISTRY_CATALOG, "license": "CC BY 4.0", "endpoint": REGISTRY_ZIP},
        {"name": "ID Vilnius municipal topographic buildings", "url": MUNICIPAL_LAYER,
         "license": "Unverified. Coverage analysis only."},
        {"name": "Lithuanian Register of Cultural Properties", "url": KVR_LAYER,
         "license": "Registry references and cited facts only. No registry geometry included."},
    ]
    if osm:
        sources.append(OSM_BUILDING_SOURCE)
    for landmark, _ in landmarks.values():
        sources.append(
            {"name": landmark["name"] + " reference", "url": landmark["url"],
             "license": "Citation of individual factual data only."}
        )
        if "roof_url" in landmark:
            sources.append(
                {"name": landmark["name"] + " heritage assessment", "url": landmark["roof_url"],
                 "license": "Citation of individual factual data only."}
            )
    metrics = {
        "sources": sources,
        "subsurface_footprints": excluded,
        "source_features_in_bbox": len(rows),
        "invalid_or_tiny_footprints": invalid,
        "building_count": len(features),
        "height_status_counts": dict(Counter(feature["properties"]["height_status"] for feature in features)),
        "roof_shape_counts": dict(Counter(feature["properties"]["roof_shape"] or "Unknown" for feature in features)),
        "registry": registry_stats,
        "municipal": municipal,
        "osm_building_attribute_matches": osm_metrics,
        "landmarks": outcomes,
    }
    return {"type": "FeatureCollection", "features": features}, metrics
