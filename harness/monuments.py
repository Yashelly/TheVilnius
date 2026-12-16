"""Compile reviewed public art against mapped points; inventory the remaining candidates."""

import math
from datetime import date

from shapely.geometry import Point, box, shape

from .architecture import Model
from .landmark_bridge import _public_art
from .landmark_kudirka import kudirka_memorial
from .monument_forms import FORMS
from .monument_figures import hound_group
from .monument_uzupis import uzupis_angel


def _deck_spear(model, spec, features, lon, lat):
    axis, deck = (features.get(spec[k]) for k in ("deck_axis", "deck_outline"))
    if (not axis or not deck or axis["geometry"]["type"] != "LineString"
            or axis["properties"].get("structure") != "centerline" or axis["properties"]["kind"] != "bridge"
            or deck["properties"].get("structure") != "deck-outline"
            or not shape(deck["geometry"]).covers(Point(lon, lat))
            or not axis["properties"].get("name") or axis["properties"]["name"] != deck["properties"]["name"]):
        raise ValueError(f"Monument {spec['id']} needs a matching bridge deck and axis")
    coords = axis["geometry"]["coordinates"]
    a, b = coords[0], coords[-1]
    dx = (b[0] - a[0]) * 111320 * math.cos(math.radians(lat))
    dz = (a[1] - b[1]) * 111132
    length = math.hypot(dx, dz)
    if not length:
        raise ValueError(f"Closed or degenerate deck axis for {spec['id']}")
    direction = 1 if dx >= 0 else -1
    _public_art(model, (0, 0), (-dz * direction / length, dx * direction / length))
    return deck["id"]


def compile_monuments(config, geography, buildings=None):
    features = {f["id"]: f for f in geography["features"]}
    points = {key: f for key, f in features.items() if f["properties"].get("public_art")}
    bounds = box(*config["bbox"])
    views, models = [], []
    ids = {view["id"] for group in ("landmarks", "street_views", "road_views") for view in config.get(group, [])}
    ids.add("overview")
    targets = set()
    supports = {f["id"]: shape(f["geometry"]) for f in (buildings or {}).get("features", [])}
    for spec in config["monuments"]:
        key, target = spec["id"], spec["target"]
        if key in ids or target in targets or target not in points:
            raise ValueError(f"Duplicate monument or missing mapped point: {key} / {target}")
        ids.add(key)
        targets.add(target)
        lon, lat = points[target]["geometry"]["coordinates"]
        camera = spec["camera"]
        heights = (camera["eye_height_m"], camera["target_height_m"])
        if not bounds.covers(Point(camera["eye"])) or not all(map(math.isfinite, heights)) or heights[0] <= 0:
            raise ValueError(f"Invalid approach camera for {key}")
        model = Model()
        view = dict(id=key, name=spec["name"], lon=lon, lat=lat, camera=camera)
        detail = dict(target=target, name=spec["name"], origin=[lon, lat], parts=model.parts,
                      evidence=spec["estimated"], sources=spec["sources"], monument=dict(
                          observed=spec["observed"], reviewed=date.fromisoformat(spec["reviewed"]).isoformat()))
        if not all([spec["estimated"], spec["observed"], spec["sources"]]):
            raise ValueError(f"Incomplete monument evidence for {key}")
        recipe = spec["recipe"]
        if recipe == "wall_plaque" and buildings is not None:
            wall = supports.get(spec["wall_target"])
            if wall is None or wall.boundary.distance(Point(lon, lat)) > .000025:
                raise ValueError(f"Missing nearby plaque support for {key}")
            detail["monument"]["support"] = spec["wall_target"]
        elif recipe == "wall_plaque":
            detail["monument"]["support"] = spec["wall_target"]
        if recipe in FORMS:
            FORMS[recipe](model, spec)
        elif recipe == "kudirka_memorial":
            kudirka_memorial(model, {})
        elif recipe == "uzupis_angel":
            uzupis_angel(model, spec)
        elif recipe == "hound_group":
            hound_group(model, spec)
        elif recipe == "ray_spear":
            deck_id = _deck_spear(model, spec, features, lon, lat)
            view["monument_deck"] = detail["monument_deck"] = deck_id
        else:
            raise ValueError(f"Unknown monument recipe for {key}: {recipe}")
        views.append(view)
        models.append(detail)
    return models, views, dict(mapped_points=len(points), modeled_points=len(models),
                               awaiting_review=len(points) - len(models))
