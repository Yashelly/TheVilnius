"""A detailed market hall tied to its mapped courtyard footprint."""

from math import ceil, isfinite

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient

from .landmark_next import _Surfaces, _glazing, _sides


_GLASS = ("#7d9595", "#91a7a5", "#a3b4ae", "#788f91")
_STEEL = "#465453"
# OpenStreetMap contributors, ODbL 1.0. The historical inner ring survives in
# the verified Vilnius render tile. Only this review can supply a missing ring.
_ARCHIVE = {
    "source": "https://www.openstreetmap.org/relation/10546998/history",
    "tile_sha256": "b45e82ff9aad9ab2451971753f3b6811d7cff81b3e69a9953ede89ff4efcdb26",
}


def _archived_courtyard(frame, envelope):
    """Use a reviewed canopy boundary only in the model of the replacement way."""
    names = [f"courtyard{i}" for i in range(4)]
    anchors = frame.get("anchors")
    params = frame.get("params")
    if (frame.get("id") != "building-osm-way-761015593" or frame.get("floors") != 3
            or frame.get("interior_rings") or not isinstance(params, dict)
            or params.get("archived_courtyard") != _ARCHIVE
            or not isinstance(anchors, dict) or set(anchors) != set(names)):
        raise ValueError("Paupys Market needs the reviewed courtyard anchors and historical OSM source")
    corners = [anchors[name] for name in names]
    if any(not isinstance(p, (list, tuple)) or len(p) != 2 or
           any(type(v) not in (int, float) or not isfinite(v) for v in p) for p in corners):
        raise ValueError("Paupys Market courtyard anchors must be finite local points")
    court = Polygon(corners)
    # The reviewed way covers about 2,080 m² and surrounds the 571 m² canopy
    # by at least 6.8 m. A changed shell or displaced corner needs a new review.
    if (not envelope.is_valid or not 2050 <= envelope.area <= 2130 or not court.is_valid
            or len(court.convex_hull.exterior.coords) != 5 or not 565 <= court.area <= 580
            or not envelope.contains(court) or envelope.boundary.distance(court) < 6):
        raise ValueError("Paupys Market archived courtyard does not fit the current outline")
    # Polygon and _sides close the ring. The support loop needs each corner once.
    return corners


def paupys_market(model, frame):
    """Rebuild the mapped perimeter shell and glass canopy inside the courtyard hole."""
    outer = frame["ring"]
    holes = frame.get("interior_rings", [])
    height = frame["height"]
    if height < 7 or len(outer) < 4:
        raise ValueError("Paupys Market needs its mapped multi-storey courtyard footprint")

    envelope = Polygon(outer)
    params = frame.get("params")
    if frame.get("anchors") or (isinstance(params, dict) and "archived_courtyard" in params):
        holes = [_archived_courtyard(frame, envelope)]
    if len(holes) != 1:
        raise ValueError("Paupys Market needs its mapped multi-storey courtyard footprint")
    footprint = Polygon(outer, holes)
    courtyard = Polygon(holes[0])
    if not footprint.is_valid or not courtyard.is_valid or not envelope.covers(courtyard):
        raise ValueError("Paupys Market courtyard does not match the mapped building relation")
    if not 500 <= courtyard.area <= 700:
        raise ValueError(f"Unexpected Paupys Market glass courtyard area: {courtyard.area:.1f} m²")

    surfaces = _Surfaces()
    wall_rings = [outer, *holes]
    for index, ring in enumerate(wall_rings):
        for side in _sides(ring):
            if side.length < 3:
                continue
            if index == 0:
                walls = "#71594a"
                _glazing(surfaces, side, 0.7, min(4.5, height - 2), 1, 3.8, 0.08, 0.06,
                         ("#596a6d", "#718182", "#8a9490", "#627579"))
                if height > 8:
                    _glazing(surfaces, side, 5.2, height - 1.2, 2, 4.8, 0.09, 0.06,
                             ("#5c7072", "#7b8d8a", "#94a19b", "#667b7c"))
            else:
                walls = "#62584e"
                _glazing(surfaces, side, 0.8, height - 1.5, 3, 3.4, 0.06, 0.07,
                         ("#52696c", "#6e8687", "#819391", "#5c7478"))
            surfaces.wall(side, 0, 1, -0.3, height, walls)

    # Triangulate the outer roof with its courtyard hole intact.
    for triangle in constrained_delaunay_triangles(footprint).geoms:
        points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
        surfaces.face("#4d5552", [(x, height, z) for x, z in points])

    # The installer documents an approximately 600 m² sloped glass structure.
    # The OSM inner ring measures approximately 570 m² and bounds the modeled roof.
    if not envelope.covers(courtyard) or footprint.intersection(courtyard).area > 0.01:
        raise ValueError("Paupys Market glass roof would leave its mapped courtyard void")
    min_x, min_z, max_x, max_z = courtyard.bounds
    long_axis_x = max_x - min_x >= max_z - min_z
    low, high = (min_z, max_z) if long_axis_x else (min_x, max_x)
    span = high - low
    if span < 10:
        raise ValueError("Paupys Market courtyard is too narrow for the glass canopy")
    roof_base, rise = height + 1.05, 1.4

    def roof_y(x, z):
        cross = z if long_axis_x else x
        return roof_base + rise * (cross - low) / span

    for triangle in constrained_delaunay_triangles(courtyard).geoms:
        points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
        center = triangle.centroid
        material = _GLASS[round(center.x * 17 + center.y * 11) % len(_GLASS)]
        surfaces.face(material, [(x, roof_y(x, z), z) for x, z in points])

    # Steel mullions follow lines clipped to the surveyed courtyard polygon.
    spacing = 2.4
    count = max(3, ceil(span / spacing))
    cross_low, cross_high = (min_x, max_x) if long_axis_x else (min_z, max_z)
    for index in range(1, count):
        cross = low + span * index / count
        if long_axis_x:
            line = LineString([(cross_low - 1, cross), (cross_high + 1, cross)])
        else:
            line = LineString([(cross, cross_low - 1), (cross, cross_high + 1)])
        clipped = line.intersection(courtyard)
        segments = [clipped] if clipped.geom_type == "LineString" else list(getattr(clipped, "geoms", []))
        for segment in segments:
            if segment.geom_type != "LineString" or segment.length < 1:
                continue
            band = segment.buffer(0.055, cap_style="flat").intersection(courtyard)
            pieces = constrained_delaunay_triangles(band)
            for triangle in pieces.geoms:
                points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
                surfaces.face(_STEEL, [(x, roof_y(x, z) + 0.035, z) for x, z in points])

    # Perimeter posts carry the canopy from the courtyard floor to the sloped frame.
    step = max(1, len(holes[0]) // 10)
    for x, z in holes[0][::step]:
        model.box([x, (roof_y(x, z) - 0.15) / 2, z],
                  [0.17, roof_y(x, z) + 0.15, 0.17], _STEEL)

    surfaces.finish(model)
