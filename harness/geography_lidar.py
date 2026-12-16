"""Generate terrain from classified Vilnius municipal lidar point clouds."""

from collections import Counter
import base64
import json
import math
import os
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

import laspy
import numpy as np
from pyproj import Transformer
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from .geography_osm import bbox_key

TILE_INDEX = (
    "https://services1.arcgis.com/usA3lHW20rGU6glp/arcgis/rest/services/"
    "Nomenklatura/FeatureServer/0/query"
)
TILE_URL = "https://isorei.blob.core.windows.net/isorei/LIDAR/{tile}.las"
TERRAIN_SOURCE = {
    "name": "Vilnius municipal GIS lidar",
    "url": "https://maps.vilnius.lt/lt",
    "license": "Public download. Redistribution terms unverified.",
}
GRID_METRES = 2.0
PADDING_METRES = 16.0
PROJECT = Transformer.from_crs(4326, 3346, always_xy=True)


def _tile_ids(context):
    params = urlencode({
        "geometry": ",".join(map(str, context.bbox)),
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "NOM_DOWNL",
        "returnGeometry": "false",
        "f": "json",
    })
    path = context.fetch(f"municipal-tiles-{bbox_key(context.bbox)}.json", f"{TILE_INDEX}?{params}")
    response = json.loads(path.read_text(encoding="utf-8"))
    tiles = {feature["attributes"]["NOM_DOWNL"] for feature in response.get("features", [])}
    if not tiles or response.get("exceededTransferLimit"):
        raise ValueError(f"Municipal lidar index returned incomplete coverage for {context.bbox}")
    return sorted(tiles)


def _projected_grid(bbox):
    west, south, east, north = bbox
    x, y = PROJECT.transform([west, west, east, east], [south, north, south, north])
    return tuple(
        np.arange(
            math.floor((min(axis) - PADDING_METRES) / GRID_METRES) * GRID_METRES,
            math.ceil((max(axis) + PADDING_METRES) / GRID_METRES) * GRID_METRES,
            GRID_METRES,
        )
        for axis in (x, y)
    )


def _read_tile(path, x_edges, y_edges, ground_sum, ground_count, roof_top, roof_count):
    class_counts = Counter()
    with laspy.open(path) as reader:
        date = reader.header.creation_date
        crs = reader.header.parse_crs()
        for points in reader.chunk_iterator(600_000):
            x = np.asarray(points.x)
            y = np.asarray(points.y)
            col = np.floor((x - x_edges[0]) / GRID_METRES).astype(int)
            row = np.floor((y - y_edges[0]) / GRID_METRES).astype(int)
            inside = ((col >= 0) & (col < ground_count.shape[1])
                      & (row >= 0) & (row < ground_count.shape[0]))
            classes = np.asarray(points.classification)[inside]
            class_counts.update(dict(zip(*np.unique(classes, return_counts=True))))
            ground = classes == 2
            roof = classes == 6
            z = np.asarray(points.z)[inside]
            col, row = col[inside], row[inside]
            np.add.at(ground_sum, (row[ground], col[ground]), z[ground])
            np.add.at(ground_count, (row[ground], col[ground]), 1)
            np.maximum.at(roof_top, (row[roof], col[roof]), z[roof])
            np.add.at(roof_count, (row[roof], col[roof]), 1)
    return class_counts, date.isoformat() if date else None, crs.name if crs else None


def _fill_ground(ground_sum, ground_count):
    measured = ground_count > 0
    if not np.any(measured):
        raise ValueError("No classified ground returns in municipal lidar sample")
    ground = np.empty(ground_sum.shape, dtype=np.float32)
    ground[measured] = ground_sum[measured] / ground_count[measured]
    measured_cells = np.argwhere(measured)
    missing_cells = np.argwhere(~measured)
    tree = cKDTree(measured_cells)
    count = min(8, len(measured_cells))
    distance, index = tree.query(missing_cells, k=list(range(1, count + 1)))
    weights = 1.0 / np.maximum(distance, 1.0) ** 2
    ground[~measured] = np.sum(ground[measured][index] * weights, axis=1) / weights.sum(axis=1)
    gaps = np.zeros(ground.shape, dtype=np.float32)
    gaps[~measured] = distance[:, 0] * GRID_METRES
    return ground, gaps


def lidar_surface(context):
    key = bbox_key(context.bbox)
    cache_file = context.cache / f"municipal-surface-v1-{key}.npz"
    tiles = _tile_ids(context)
    paths = {}
    source_checksums = {}
    for tile in tiles:
        cache_key = f"municipal-lidar-{tile}.las"
        path = context.fetch(cache_key, TILE_URL.format(tile=tile))
        paths[tile] = path
        receipt = getattr(context, "records", {}).get(cache_key)
        if receipt:
            source_checksums[tile] = receipt["sha256"]
        else:
            status = path.stat()
            source_checksums[tile] = f"{status.st_size}-{status.st_mtime_ns}"
    if cache_file.exists():
        with np.load(cache_file) as cache:
            if json.loads(str(cache["summary"])).get("sourceChecksums") == source_checksums:
                return cache_file
    x_edges, y_edges = _projected_grid(context.bbox)
    shape = len(y_edges), len(x_edges)
    ground_sum = np.zeros(shape, dtype=np.float64)
    ground_count = np.zeros(shape, dtype=np.int32)
    roof_top = np.full(shape, -np.inf, dtype=np.float32)
    roof_count = np.zeros(shape, dtype=np.int32)
    class_counts, dates, names = Counter(), set(), set()
    for path in paths.values():
        counts, date, name = _read_tile(path, x_edges, y_edges, ground_sum, ground_count, roof_top, roof_count)
        class_counts.update(counts)
        dates.add(date or "not recorded")
        names.add(name or "not embedded")
    ground, gaps = _fill_ground(ground_sum, ground_count)
    roof_top[roof_count == 0] = np.nan
    summary = json.dumps({
        "tiles": tiles,
        "sourceChecksums": source_checksums,
        "headerDates": sorted(dates),
        "embeddedCrs": sorted(names),
        "classCounts": {str(k): int(v) for k, v in class_counts.items()},
    }, sort_keys=True)
    with NamedTemporaryFile(dir=context.cache, suffix=".npz", delete=False) as target:
        temp_path = target.name
    try:
        np.savez_compressed(
            temp_path,
            west_east=x_edges + GRID_METRES / 2,
            north_south=y_edges + GRID_METRES / 2,
            ground=ground, ground_count=ground_count, gaps=gaps,
            roof_top=roof_top, roof_count=roof_count, summary=summary,
        )
        os.replace(temp_path, cache_file)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    return cache_file


def build_terrain(context, surface_path=None):
    path = surface_path or lidar_surface(context)
    west, south, east, north = context.bbox
    west_m, east_m = PROJECT.transform([west, east], [(south + north) / 2] * 2)[0]
    south_m, north_m = PROJECT.transform([(west + east) / 2] * 2, [south, north])[1]
    columns = math.ceil((east_m - west_m) / 10) + 1
    rows = math.ceil((north_m - south_m) / 10) + 1
    longitude, latitude = np.meshgrid(np.linspace(west, east, columns), np.linspace(north, south, rows))
    x, y = PROJECT.transform(longitude, latitude)
    with np.load(path) as data:
        row = (y - data["north_south"][0]) / GRID_METRES
        column = (x - data["west_east"][0]) / GRID_METRES
        elevation = map_coordinates(data["ground"], [row, column], order=1, mode="nearest")
        gap = map_coordinates(data["gaps"], [row, column], order=1, mode="nearest")
        metadata = json.loads(data["summary"].item())
        patch = context.config.get("terrain_detail_normal")
        detail_normal = _detail_normal(data, context.bbox, patch, metadata) if patch else None
        detail_height = _detail_height(data, patch, metadata) if patch else None
    metadata.pop("sourceChecksums")
    coverage = {
        "within10mOfGroundReturn": round(float(np.mean(gap <= 10)), 4),
        "maxDistanceToGroundReturnM": round(float(np.max(gap)), 1),
    }
    terrain = {
        "bbox": list(context.bbox),
        "columns": columns,
        "rows": rows,
        "elevations": np.round(elevation.astype(float), 2).ravel().tolist(),
        "source": TERRAIN_SOURCE["name"],
        "datum": "Vertical datum unverified",
        "coverage": coverage,
    }
    if detail_normal:
        terrain["detail_normal"] = detail_normal
        terrain["detail_height"] = detail_height
    return terrain, {
        "sources": [TERRAIN_SOURCE],
        "terrain": {
            **metadata, **coverage,
            "minimumM": round(float(np.min(elevation)), 2),
            "maximumM": round(float(np.max(elevation)), 2),
            "interpolation": "2 m mean of classified ground returns, inverse-distance gap fill, approximately 10 m output",
            "caveats": [
                "EPSG:3346 horizontal CRS inferred from the source sheet index.",
                "Elevations are treated as metres. The LAS headers omit the vertical datum and reuse terms are unverified.",
                "Water and bridge decks are not measured by the ground grid.",
            ],
        },
    }


def _detail_height(data, patch, metadata):
    west, south, east, north = patch["bbox"]
    width, height = patch["width"], patch["height"]
    lon, lat = np.meshgrid(np.linspace(west, east, width), np.linspace(north, south, height))
    x, y = PROJECT.transform(lon, lat)
    ground = map_coordinates(data["ground"], [(y - data["north_south"][0]) / GRID_METRES,
                                               (x - data["west_east"][0]) / GRID_METRES], order=1, mode="nearest")
    origin = math.floor(float(ground.min()))
    cm = np.rint((ground - origin) * 100)
    if cm.max() > 32767:
        raise ValueError("Terrain detail height range exceeds int16 centimetres")
    return dict(bbox=list(patch["bbox"]), width=width, height=height, fade_m=patch["fade_m"],
                origin_m=origin, heights_i16le=base64.b64encode(cm.astype("<i2").tobytes()).decode("ascii"),
                source=TERRAIN_SOURCE["name"], date=metadata["headerDates"], status="Derived")


def _detail_normal(data, area_bbox, patch, metadata):
    """Encode measured ground gradients, east and south components, for a bounded shader patch."""
    west, south, east, north = patch["bbox"]
    aw, ass, ae, an = area_bbox
    width, height = patch["width"], patch["height"]
    if not (aw <= west < east <= ae and ass <= south < north <= an):
        raise ValueError("Terrain normal patch must be inside its source area")
    if not (isinstance(width, int) and isinstance(height, int) and 2 <= width <= 256 and 2 <= height <= 256):
        raise ValueError("Terrain normal patch dimensions must be integers between 2 and 256")
    fade = patch["fade_m"]
    if not isinstance(fade, (int, float)) or not math.isfinite(fade) or fade <= 0:
        raise ValueError("Terrain normal patch fade_m must be positive")
    lon, lat = np.meshgrid(np.linspace(west, east, width), np.linspace(north, south, height))
    x, y = PROJECT.transform(lon, lat)
    row = (y - data["north_south"][0]) / GRID_METRES
    col = (x - data["west_east"][0]) / GRID_METRES
    ground = map_coordinates(data["ground"], [row, col], order=1, mode="nearest").astype(float)
    gaps = map_coordinates(data["gaps"], [row, col], order=1, mode="nearest")
    # Grid rows run north to south, matching world +Z. This derives gradients in the
    # city frame rather than treating latitude and longitude degrees as equal distances.
    dx = (east - west) * 111320 * math.cos(math.radians((north + south) / 2)) / (width - 1)
    dz = (north - south) * 111132 / (height - 1)
    slope_z, slope_x = np.gradient(ground, dz, dx)
    scale = np.sqrt(1 + slope_x * slope_x + slope_z * slope_z)
    rg = np.stack((-slope_x / scale, -slope_z / scale), axis=-1)
    encoded = np.rint(np.clip(rg * 0.5 + 0.5, 0, 1) * 255).astype(np.uint8)
    return dict(bbox=list(patch["bbox"]), width=width, height=height, fade_m=fade,
                rg8=base64.b64encode(encoded.tobytes()).decode("ascii"),
                source=TERRAIN_SOURCE["name"], date=metadata["headerDates"], status="Derived",
                method="Normals from bilinear samples of 2 m classified lidar ground grid; rows north to south",
                within10mOfGroundReturn=round(float(np.mean(gaps <= 10)), 4),
                maxDistanceToGroundReturnM=round(float(np.max(gaps)), 1),
                caveat="Ground-gap interpolation and source vertical datum are unverified.")
