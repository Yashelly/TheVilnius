# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify and optionally fetch a georeferenced ORT10LT square for a local roof survey."""

import hashlib
import io
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import numpy as np
from PIL import Image
from shapely import transform
from shapely.geometry import Polygon, shape

from .roof_source import CREDIT, LICENCE, SERVICE, SOURCE

_METRES_PER_PIXEL = 0.20
_RADIUS = 6378137
_MAX_JSON = 128 * 1024
_MAX_PNG = 40 * 1024 * 1024
_AXES = ("xmin", "ymin", "xmax", "ymax")
_MERCATOR = (3857, 102100, 102113)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _read(stream, limit):
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("ORT10LT response or cached file exceeds the size limit")
    return data


def _download(url, limit):
    request = Request(url, headers={"User-Agent": "VilniusRoofStudy/1.0"})
    with build_opener(_NoRedirect()).open(request, timeout=60) as response:
        return _read(response, limit)


def _request(lon, lat, size):
    if (type(size) is not int or not 1 <= size <= 3000
            or type(lon) not in (int, float) or not -180 <= lon <= 180
            or type(lat) not in (int, float) or not -85.05112878 <= lat <= 85.05112878):
        raise ValueError("Expected WGS84 coordinates in the Web Mercator domain and an integer size of 1 to 3000")
    x = _RADIUS * math.radians(lon)
    y = _RADIUS * math.asinh(math.tan(math.radians(lat)))
    radius = _METRES_PER_PIXEL / math.cos(math.radians(lat)) * size / 2
    bounds = (x - radius, y - radius, x + radius, y + radius)
    params = dict(bbox=",".join(f"{v:.6f}" for v in bounds), bboxSR=3857, imageSR=3857,
                  size=f"{size},{size}", format="png32", layers="show:6")
    url = SERVICE + "/export?" + urlencode(params)
    expected = dict(credit=CREDIT, licence=LICENCE, source=SOURCE, service=SERVICE,
                    lon=lon, lat=lat, size=size, url=url + "&f=image", verification=url + "&f=json")
    return bounds, expected


def _check_extent(extent, bounds):
    if not isinstance(extent, dict) or not isinstance(extent.get("spatialReference"), dict):
        raise ValueError("Missing ORT10LT extent or spatial reference")
    crs = extent["spatialReference"]
    if crs.get("wkid") not in _MERCATOR or crs.get("latestWkid", 3857) not in _MERCATOR:
        raise ValueError("ORT10LT export must use Web Mercator")
    for axis, target in zip(_AXES, bounds):
        actual = extent.get(axis)
        if type(actual) not in (int, float) or not math.isclose(actual, target, rel_tol=0, abs_tol=.015):
            raise ValueError(f"Unexpected ORT10LT {axis}")


def _decode(data, size):
    try:
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            if image.size != (size, size) or image.is_animated:
                raise ValueError("Unexpected ORT10LT image dimensions or frame count")
            image.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            return np.asarray(image.convert("RGB"), dtype=np.uint8)
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Invalid ORT10LT PNG") from error


def load_export(folder: Path, key: str, lon: float, lat: float, size: int, *, fetch=False):
    """Return a verified receipt and RGB array. Only an absent pair can trigger a download."""
    if not isinstance(fetch, bool):
        raise ValueError("fetch must be a boolean")
    if (not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}", key)
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", key, re.I)):
        raise ValueError("Invalid ORT10LT cache key")
    bounds, expected = _request(lon, lat, size)
    receipt, image = (Path(folder) / (key + suffix) for suffix in (".json", ".png"))
    for path in (receipt, image):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular cache file at {path}")
    if receipt.exists() or image.exists() or not fetch:
        if not (receipt.is_file() and image.is_file()):
            raise FileNotFoundError(f"Missing ORT10LT receipt or PNG for {key}")
        with receipt.open("rb") as stream:
            meta = json.loads(_read(stream, _MAX_JSON))
        if not isinstance(meta, dict) or any(meta.get(k) != v for k, v in expected.items()):
            raise ValueError(f"ORT10LT receipt does not match the requested export for {key}")
        _check_extent(meta.get("extent"), bounds)
        if not isinstance(meta.get("retrieved"), str) or not datetime.fromisoformat(meta["retrieved"]).tzinfo:
            raise ValueError("Missing ORT10LT retrieval timestamp")
        with image.open("rb") as stream:
            data = _read(stream, _MAX_PNG)
        if hashlib.sha256(data).hexdigest() != meta.get("sha256"):
            raise ValueError(f"ORT10LT SHA-256 mismatch for {key}")
        return meta, _decode(data, size)

    reply = json.loads(_download(expected["verification"], _MAX_JSON))
    if not isinstance(reply, dict) or reply.get("width") != size or reply.get("height") != size:
        raise ValueError("Missing or incompatible ORT10LT export dimensions")
    _check_extent(reply.get("extent"), bounds)
    # Use the same fixed export parameters for both requests. Ignore the server's href.
    data = _download(expected["url"], _MAX_PNG)
    rgb = _decode(data, size)
    meta = dict(expected, extent=reply["extent"], retrieved=datetime.now(timezone.utc).isoformat(),
                sha256=hashlib.sha256(data).hexdigest())
    receipt.parent.mkdir(parents=True, exist_ok=True)
    with image.open("xb") as png, receipt.open("x", encoding="utf-8") as record:
        png.write(data)
        json.dump(meta, record, ensure_ascii=False, indent=2)
    return meta, rgb


def pixel_outline(geometry, meta):
    """Project a WGS84 polygon, including courtyards, into pixels from the top left."""
    if not isinstance(geometry, Polygon) and not (isinstance(geometry, dict) and geometry.get("type") == "Polygon"):
        raise ValueError("Expected a Polygon footprint")
    polygon = geometry if isinstance(geometry, Polygon) else shape(geometry)
    if polygon.is_empty or not polygon.is_valid:
        raise ValueError("Expected a valid Polygon footprint")
    west, south, east, north = polygon.bounds
    if not (-180 <= west < east <= 180 and -85.05112878 <= south < north <= 85.05112878):
        raise ValueError("Footprint is outside the Web Mercator domain")
    extent, size = meta["extent"], meta["size"]

    def pixels(coords):
        lon, lat = np.deg2rad(coords).T
        x = _RADIUS * lon
        y = _RADIUS * np.arcsinh(np.tan(lat))
        return np.column_stack(((x - extent["xmin"]) * size / (extent["xmax"] - extent["xmin"]),
                                (extent["ymax"] - y) * size / (extent["ymax"] - extent["ymin"])))

    return transform(polygon, pixels)
