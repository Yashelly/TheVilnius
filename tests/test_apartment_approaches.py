# SPDX-License-Identifier: GPL-3.0-or-later
"""Fictional apartment blocks with breaks in the municipal mowing inventory."""

from copy import deepcopy
from math import cos, radians
import unittest

from shapely.affinity import affine_transform, rotate
from shapely.geometry import LineString, MultiPolygon, Polygon, box, mapping

from scripts import panel_city
from scripts.apartment_approaches import approach_layouts
from scripts.panel_entrances import access_index
from test_panel_series import WALL_PALETTES


KEY = "building-osm-way-123"
LAT = 54.7


def scene(*, family="brick", gaps=(8, 24, 40, 56), opposite=(), angle=0, reverse=False,
          drive=True, perturb=0):
    def feature(key, geometry, **props):
        geom = rotate(geometry, angle, origin=(0, 0))
        lon_lat = affine_transform(geom, (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT))
        return dict(id=key, type="Feature", geometry=mapping(lon_lat), properties=props)

    corners = [(0, 0), (64, 0), (64 - perturb, 12), (24, 12), (0, 12)]
    block = feature(KEY, Polygon(corners[::-1] if reverse else corners), floors=5, building_type="yes",
                    fabric=dict(family=family, roof="gabled"), activity=dict(registeredPurposes=[dict(code=140)]))
    grass = []
    for sign, centres in ((1, gaps), (-1, opposite)):
        start = 0
        y = 13 if sign == 1 else -5
        for x in centres:
            grass.append(box(start, y, x - 1.5, y + 4))
            start = x + 1.5
        grass.append(box(start, y, 64, y + 4))
    cover = feature("vilnius-mowing-1", MultiPolygon(grass), cover="lawn")
    road = feature("way", LineString([(-5, 20), (67, 20)]), kind="road" if drive else "path",
                   highway="service" if drive else "footway")
    return dict(buildings=dict(features=[block]), geography=dict(features=[road]),
                land_cover=dict(features=[cover]), origin=[25.3, LAT])


def layouts(source, nodes=None):
    access = access_index(source.get("geography", {}).get("features", []))
    return [f["properties"]["fabric"] for _, f in
            approach_layouts(source, {KEY: nodes or []}, LAT, access)]


def connected(x, *, kind="approach", offset=0):
    east = 111320 * cos(radians(LAT))
    return dict(kind=kind, lon=25.3 + x / east, lat=LAT, connected=True,
                approach_from=[25.3 + (x + offset) / east, LAT - 3 / 111132])


class Approaches(unittest.TestCase):
    def test_regular_walks_face_the_driveway_despite_a_shorter_wall_or_a_single_back_gap(self):
        for family in ("panel-renovated", "panel-balcony", "brick", "rendered", "panel", "plaster", "contemporary"):
            with self.subTest(family=family):
                source = scene(family=family, opposite=(31,), perturb=.01)
                before = deepcopy(source)
                row, = layouts(source)
                field = "panel_entrances" if family.startswith("panel-") else "apartment_entrances"
                self.assertEqual(row[field], [[-24, 6], [-8, 6], [8, 6], [24, 6]])
                self.assertEqual(row["entrance_basis"], ["Estimated from lawn gaps and a driveway"] * 4)
                self.assertEqual(source, before)

    def test_rotation_winding_and_public_path(self):
        for angle in (0, 37, 90, 169, 271):
            front, = layouts(scene(angle=angle, drive=False))
            reverse, = layouts(scene(angle=angle, reverse=True, drive=False))
            self.assertEqual(front, reverse)
            self.assertEqual(len(front["apartment_entrances"]), 4)
            self.assertEqual(front["entrance_basis"][0], "Estimated from lawn gaps and a footpath")

    def test_reject_partial_rows_competing_gaps_and_unrelated_uses(self):
        for source in (scene(gaps=()), scene(gaps=(32,)), scene(gaps=(8, 24, 56)),
                       scene(gaps=(8, 24)), scene(opposite=(16, 48)), scene(family="office")):
            self.assertEqual(layouts(source), [])
        source = scene()
        source["buildings"]["features"][0]["properties"]["activity"]["registeredPurposes"] = [dict(code=810)]
        self.assertEqual(layouts(source), [])
        self.assertNotIn(KEY, panel_city.panel_ids(source))

    def test_require_municipal_lawns_and_public_ground_access(self):
        for update in (dict(access="private"), dict(bridge=True), dict(foot="no"), dict(layer=1),
                       dict(service="parking_aisle"), dict(highway="primary")):
            source = scene()
            source["geography"]["features"][0]["properties"].update(update)
            self.assertEqual(layouts(source), [])
        source = scene()
        source["land_cover"]["features"][0]["id"] = "osm-lawn"
        self.assertEqual(layouts(source), [])
        del source["land_cover"]
        self.assertEqual(layouts(source), [])

    def test_registered_stairs_override_conflicting_walks_even_without_a_lawn_layer(self):
        source = scene()
        # Two mapped stairs face south. The four walks face north.
        east = 111320 * cos(radians(LAT))
        markers = [dict(kind="yes", flats=True, lon=25.3 + 48 / east, lat=LAT),
                   dict(kind="staircase", lon=25.3 + 16 / east, lat=LAT)]
        row, = layouts(source, markers)
        self.assertEqual(row["apartment_entrances"], [[-16, -6], [16, -6]])
        self.assertEqual(row["entrance_basis"], ["Mapped staircase", "Mapped entrance with apartment ranges"])
        del source["land_cover"], source["geography"]
        self.assertIn(KEY, panel_city.panel_ids(source))
        self.assertEqual(layouts(source, markers), [row])

    def test_never_replace_partial_or_unusable_mapped_evidence_with_a_lawn_guess(self):
        west = dict(kind="staircase", lon=25.3 + 8 / (111320 * cos(radians(LAT))), lat=LAT)
        for other in (west, dict(west, kind="main"), dict(west, lon=25.3), dict(west, lat=LAT + .0005)):
            self.assertEqual(layouts(scene(), [west, other]), [])

    def test_public_footpaths_can_complete_a_stair_row_but_not_add_a_side_door(self):
        source = scene()
        stairs = [connected(x, kind="staircase") for x in (24, 40, 56)]
        row, = layouts(source, [connected(8, kind="yes"), *stairs])
        self.assertEqual(row["apartment_entrances"], [[-24, -6], [-8, -6], [8, -6], [24, -6]])
        self.assertEqual(row["entrance_basis"][0], "Mapped entrance connected to a footpath")
        for extra in (connected(8, offset=10), connected(16), dict(connected(8), lat=LAT + 12 / 111132)):
            row, = layouts(source, [extra, *stairs])
            self.assertEqual(row["entrance_basis"], ["Mapped staircase"] * 3)

    def test_unmarked_endpoints_need_a_regular_complete_row_of_exterior_routes(self):
        source = scene()
        del source["land_cover"], source["geography"]
        nodes = [connected(x) for x in (8, 24, 40, 56)]
        row, = layouts(source, nodes)
        self.assertEqual(row["entrance_basis"], ["Estimated from a footpath endpoint"] * 4)
        self.assertEqual(layouts(source, nodes[1:]), [])
        self.assertEqual(layouts(source, [connected(8, offset=12), *nodes[1:]]), [])

    def test_tight_end_only_omits_that_linked_stair_and_preserves_marker_centres(self):
        marked = dict(connected(40, kind="yes"), flats=True, lat=LAT + .012 / 111132)
        nodes = [marked, connected(.9, kind="staircase"), connected(24, kind="staircase")]
        outline = [(0, 0), (.9, 0), (24, 0), (40, .012), (64, 0), (64, 12), (0, 12)]
        for reverse in (False, True):
            source = scene()
            source["buildings"]["features"][0]["geometry"] = mapping(affine_transform(
                Polygon(outline[::-1] if reverse else outline),
                (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT)))
            row, = layouts(source, nodes)
            self.assertEqual(row["apartment_entrances"], [[-8, -6], [8, -5.988]])
            self.assertEqual(row["entrance_basis"], ["Mapped staircase", "Mapped entrance with apartment ranges"])
            self.assertEqual(layouts(source, nodes[::-1]), [row])
            self.assertEqual(layouts(source, nodes[:2]), [])

    def test_short_wall_does_not_move_a_marker_to_the_long_wall_behind_it(self):
        source = scene()
        outline = Polygon([(0, 0), (31, 0), (31, -1), (33, -1), (33, 0), (64, 0), (64, 12), (0, 12)])
        source["buildings"]["features"][0]["geometry"] = mapping(affine_transform(
            outline, (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT)))
        nodes = [connected(x, kind="staircase") for x in (8, 32, 56)]
        nodes[1]["lat"] -= 1 / 111132
        row, = layouts(source, nodes)
        self.assertEqual(row["apartment_entrances"], [[-24, -5.5], [24, -5.5]])

    def test_tight_ends_never_hide_a_missing_link_bad_direction_or_another_conflict(self):
        stairs = [connected(x, kind="staircase") for x in (0, 24, 40)]
        for i, patch in ((0, dict(connected=False)), (0, dict(approach_from=None)), (2, dict(kind="yes")),
                         (0, dict(approach_from=[25.3, LAT + 3 / 111132])),
                         (2, dict(kind="approach")), (0, dict(lat=LAT + .1 / 111132)),
                         (2, dict(lat=LAT + .1 / 111132)), (2, connected(25, kind="staircase")),
                         (1, connected(24, kind="staircase", offset=9)),
                         (1, dict(approach_from=[stairs[1]["lon"], LAT + 3 / 111132]))):
            with self.subTest(i=i, patch=patch):
                nodes = deepcopy(stairs)
                nodes[i].update(patch)
                self.assertEqual(layouts(scene(), nodes), [])
        source = scene()
        shed = dict(id="shed", geometry=mapping(affine_transform(box(23.9, -1.5, 24.7, -.5),
                    (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT))))
        source["buildings"]["features"].append(shed)
        self.assertEqual(layouts(source, stairs), [])

    def test_linked_stairs_cannot_overlap_around_a_concave_corner(self):
        source = scene()
        east = 111320 * cos(radians(LAT))
        outline = Polygon([(0, 0), (64, 0), (64, 12), (34, 12), (34, 25), (0, 25)])
        source["buildings"]["features"][0]["geometry"] = mapping(affine_transform(
            outline, (1 / east, 0, 0, 1 / 111132, 25.3, LAT)))

        def stairs(x, y, dx, dy):
            return dict(kind="staircase", lon=25.3 + x / east, lat=LAT + y / 111132, connected=True,
                        approach_from=[25.3 + (x + dx) / east, LAT + (y + dy) / 111132])

        # Both centres fit their own wall and are over 2.21 m apart.
        pair = [stairs(0, 0, 0, -3), stairs(35.8, 12, 0, 3)]
        self.assertEqual(layouts(source, pair + [stairs(34, 13.8, 3, 0)]), [])
        row, = layouts(source, pair + [stairs(34, 20, 3, 0)])
        self.assertEqual(len(row["apartment_entrances"]), 2)

    def test_preserve_manual_custom_and_mapped_layouts_and_skip_blocked_landings(self):
        for name in ("panel_entrances", "apartment_entrances", "entrance_reference", "entrance_basis"):
            source = scene()
            source["buildings"]["features"][0]["properties"]["fabric"][name] = []
            self.assertEqual(layouts(source), [])
        self.assertEqual(layouts(dict(scene(), architecture=[dict(target=KEY)])), [])
        self.assertEqual(layouts(scene(), [dict(kind="staircase")]), [])
        self.assertEqual(layouts(scene(), [dict(kind="approach", lon=25.3, lat=LAT)]), [])
        source = scene()
        obstacle = deepcopy(source["buildings"]["features"][0])
        obstacle["id"] = "shed"
        obstacle["geometry"] = mapping(affine_transform(box(7.5, 13, 9, 14),
            (1 / (111320 * cos(radians(LAT))), 0, 0, 1 / 111132, 25.3, LAT)))
        source["buildings"]["features"].append(obstacle)
        self.assertEqual(layouts(source), [])

    @unittest.skipUnless("panel-balcony" in WALL_PALETTES, "Requires the paired engine")
    def test_build_ordinary_only_without_touching_roof_or_duplicating_entrances(self):
        source = scene()
        self.assertEqual(panel_city.panel_ids(source), {KEY})
        self.assertEqual(panel_city.generate_panels(source, entrances={}), {"matched": 0})
        report = panel_city.generate_panels(source, entrances={KEY: []})
        self.assertEqual(report, dict(matched=0, mapped_entrances=0, approach_buildings=1, ordinary_entrance_buildings=1,
                                      entrance_buildings=1, estimated_entrances=4, estimated_entrance_walks=4))
        self.assertEqual(source["buildings"]["features"][0]["properties"]["fabric"]["roof"], "gabled")
        before = deepcopy(source)
        self.assertEqual(panel_city.generate_panels(source, entrances={KEY: []}), {"matched": 0})
        self.assertEqual(before, source)
