import io
import math
import tempfile
import unittest
import zipfile
from pathlib import Path

from harness.signal_supports import Frame
from harness.trolley_wires import build_spans, build_wires, feed_shapes

FRAME = Frame(25.28, 54.69)
BBOX = (*FRAME.back((-400, -400)), *FRAME.back((400, 400)))


def ll(*coords):
    return [FRAME.back(c) for c in coords]


def way(key, coords, width=10.0, **props):
    base = dict(kind="road", highway="primary", width=width, motorDirections=[True, True], trolleyWire=False,
                trolleyWireTag=None)
    return dict(type="Feature", id=key, geometry=dict(type="LineString", coordinates=ll(*coords)),
                properties=base | props)


def shape(*coords, routes=("12",)):
    return (list(routes), ll(*coords))


def building(x0, y0, x1, y1):
    ring = ll((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))
    return dict(type="Feature", id=f"b{x0}{y0}", geometry=dict(type="Polygon", coordinates=[ring]), properties={})


def lamp(key, x, y, style="pendant", height=8):
    return dict(type="Feature", id=key, geometry=dict(type="Point", coordinates=FRAME.back((x, y))),
                properties=dict(kind="street_lighting", style=style, height=height))


def by_id(features):
    return {f["id"]: f["properties"] for f in features}


class DeriveTests(unittest.TestCase):
    def test_a_shape_along_a_way_derives_wires_in_its_direction(self):
        features = [way("w", [(-200, 0), (200, 0)])]
        record = build_wires(features, {"s": shape((-200, 1), (200, 1))}, BBOX, source="feed")
        p = by_id(features)["w"]
        self.assertEqual((p["trolleyWire"], p["trolleyWireEvidence"], p["trolleyWireDirections"]),
                         (True, "Derived", ["forward"]))
        self.assertEqual(p["trolleyWireSource"], "feed")
        self.assertEqual(record["ways"]["ways Derived"], 1)

    def test_opposite_shapes_serve_both_directions(self):
        features = [way("w", [(-200, 0), (200, 0)])]
        build_wires(features, {"a": shape((-200, 1), (200, 1)), "b": shape((200, -1), (-200, -1))}, BBOX)
        self.assertEqual(by_id(features)["w"]["trolleyWireDirections"], ["forward", "backward"])

    def test_the_tag_stays_observed_and_gives_the_directions(self):
        features = [way("t", [(-200, 0), (200, 0)], trolleyWire=True, trolleyWireTag="yes"),
                    way("f", [(-200, 50), (200, 50)], trolleyWire=True, trolleyWireTag="backward"),
                    way("o", [(-200, 100), (200, 100)], trolleyWire=True, trolleyWireTag="yes",
                        motorDirections=[True, False])]
        build_wires(features, {}, BBOX)
        props = by_id(features)
        self.assertEqual((props["t"]["trolleyWireEvidence"], props["t"]["trolleyWireDirections"]),
                         ("Observed", ["forward", "backward"]))
        self.assertEqual(props["f"]["trolleyWireDirections"], ["backward"])
        self.assertEqual(props["o"]["trolleyWireDirections"], ["forward"])

    def test_driveways_crossing_ways_and_short_overlaps_stay_unwired(self):
        features = [way("main", [(-200, 0), (200, 0)]),
                    way("drive", [(-200, 4), (200, 4)], highway="service", service="driveway"),
                    way("cross", [(0, -100), (0, 100)]),
                    way("partial", [(-200, 0), (-200, -300)])]
        build_wires(features, {"s": shape((-200, 1), (200, 1))}, BBOX)
        props = by_id(features)
        self.assertTrue(props["main"]["trolleyWire"])
        self.assertFalse(props["drive"]["trolleyWire"])
        self.assertFalse(props["cross"]["trolleyWire"])
        self.assertFalse(props["partial"]["trolleyWire"])


class ContinuityTests(unittest.TestCase):
    def test_gaps_are_reported_per_route_and_the_gate_can_fail(self):
        # The route leaves the street for 100 m over a block with no mapped way: no wires there.
        features = [way("a", [(-300, 0), (0, 0)]), way("b", [(0, 0), (300, 0)])]
        shapes = {"s": shape((-300, 1), (-50, 1), (-30, 60), (60, 60), (80, 1), (300, 1))}
        record = build_wires(features, shapes, BBOX)
        (route,) = record["routes"]
        self.assertFalse(route["passed"])
        self.assertEqual(route["routes"], ["12"])
        self.assertTrue(any(gap["length_m"] > 15 for gap in route["gaps"]))
        self.assertEqual(record["routes_failing"], 1)
        with self.assertRaises(ValueError):
            build_wires([way("a", [(-300, 0), (0, 0)]), way("b", [(0, 0), (300, 0)])], shapes, BBOX, {"gate": "fail"})

    def test_a_feed_chord_across_a_bend_of_a_wired_street_is_tolerated(self):
        features = [way("bend", [(-300, 0), (0, 0), (40, -40), (40, -300)], trolleyWire=True, trolleyWireTag="yes")]
        record = build_wires(features, {"s": shape((-300, 1), (-20, 1), (41, -60), (41, -300))}, BBOX, {"gate": "fail"})
        (route,) = record["routes"]
        self.assertTrue(route["passed"])
        self.assertEqual(route["shape_off_street"], 1)
        self.assertLess(route["wired_share"], 1.0)

    def test_a_continuous_route_passes(self):
        features = [way("a", [(-300, 0), (0, 0)]), way("b", [(0, 0), (300, 0)])]
        record = build_wires(features, {"s": shape((-300, 1), (300, 1))}, BBOX, {"gate": "fail"})
        self.assertTrue(record["routes"][0]["passed"])
        self.assertEqual(record["routes"][0]["wired_share"], 1.0)

    def test_shapes_outside_the_area_are_not_checked(self):
        far = shape((5000, 5000), (5300, 5000))
        self.assertEqual(build_wires([way("a", [(-300, 0), (300, 0)])], {"far": far}, BBOX)["routes_checked"], 0)


class SpanTests(unittest.TestCase):
    def wired(self, key, coords, **props):
        return way(key, coords, trolleyWire=True, trolleyWireTag="yes", **props)

    def test_spans_every_35_m_with_estimated_poles(self):
        features = [self.wired("w", [(0, 0), (100, 0)])]
        report = build_spans(features, [], [], BBOX)
        spans = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        poles = [f for f in features if f["properties"]["kind"] == "wirePole"]
        self.assertEqual(len(spans), 3)
        self.assertEqual(len(poles), 6)
        self.assertEqual(report["freestanding pole"], 6)
        x, y = FRAME.to(poles[0]["geometry"]["coordinates"])
        self.assertAlmostEqual(abs(y), 5.5, places=1)

    def test_a_lamp_column_at_the_kerb_carries_the_span(self):
        features = [self.wired("w", [(0, 0), (30, 0)])]
        report = build_spans(features, [lamp("L", 16, 5.8), lamp("low", 15, -5.8, style="bowl", height=4.5)], [], BBOX)
        (span,) = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        anchors = {a["side"]: a for a in span["properties"]["anchors"]}
        self.assertEqual((anchors["left"]["type"], anchors["left"]["ref"]), ("lamp column", "L"))
        self.assertEqual(anchors["right"]["type"], "freestanding pole")
        self.assertEqual(report["lamp column"], 1)

    def test_facades_close_to_both_kerbs_take_rosettes(self):
        features = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        report = build_spans(features, [], [building(-10, 9, 40, 20), building(-10, -20, 40, -10)], BBOX)
        self.assertEqual(report["facade rosette"], 2)
        # One side only: poles, as the rule asks for facades on both sides.
        features = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        report = build_spans(features, [], [building(-10, 9, 40, 20)], BBOX)
        self.assertEqual(report["freestanding pole"], 2)

    def test_no_freestanding_pole_on_a_deck(self):
        features = [self.wired("d", [(0, 0), (30, 0)], kind="bridge", bridge=True)]
        report = build_spans(features, [], [], BBOX)
        self.assertEqual(report["unresolved: deck without a lamp column"], 2)
        self.assertFalse([f for f in features if f["properties"]["kind"] == "wirePole"])


class FeedTests(unittest.TestCase):
    def test_only_trolleybus_shapes_are_read(self):
        files = {
            "routes.txt": "route_id,route_short_name,route_type\nT,12,800\nB,1,3\n",
            "trips.txt": "route_id,service_id,trip_id,shape_id\nT,s,t1,ts\nB,s,b1,bs\n",
            "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n"
                          "ts,54.69,25.28,2\nts,54.68,25.27,1\nbs,54.6,25.2,1\nbs,54.61,25.21,2\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gtfs.zip"
            with zipfile.ZipFile(path, "w") as z:
                for name, text in files.items():
                    z.writestr(name, text)
            shapes = feed_shapes(path)
        self.assertEqual(set(shapes), {"ts"})
        self.assertEqual(shapes["ts"], (["12"], [(25.27, 54.68), (25.28, 54.69)]))


if __name__ == "__main__":
    unittest.main()


class MatchedShapesTests(unittest.TestCase):
    def test_without_the_chord_tolerance_a_chord_is_a_gap_and_matched_geometry_closes_it(self):
        from harness.trolley_wires import with_matched
        features = [way("bend", [(-300, 0), (0, 0), (40, -40), (40, -300)], trolleyWire=True, trolleyWireTag="yes")]
        chord = {"s": shape((-300, 1), (-20, 1), (41, -60), (41, -300))}
        strict = {"gate": "report", "loose_m": 0}
        self.assertFalse(build_wires(features, chord, BBOX, strict)["routes"][0]["passed"])
        street = [list(c) + [0] for c in ll((-300, 0), (0, 0), (40, -40), (40, -300))]
        matched = with_matched(chord, {"s": {"geometry": street}})
        self.assertTrue(build_wires(features, matched, BBOX, strict)["routes"][0]["passed"])


class SectorSpanTests(unittest.TestCase):
    def test_no_pole_inside_a_turn_sector(self):
        features = [way("w", [(0, 0), (30, 0)], trolleyWire=True, trolleyWireTag="yes"),
                    dict(type="Feature", id="t-sector", properties=dict(kind="transitSweep"),
                         geometry=dict(type="Polygon", coordinates=[ll((5, 4), (25, 4), (25, 12), (5, 12), (5, 4))]))]
        report = build_spans(features, [], [], BBOX)
        poles = [FRAME.to(f["geometry"]["coordinates"]) for f in features if f["properties"]["kind"] == "wirePole"]
        self.assertEqual(report["poles kept off a turn sector"], 1)
        self.assertTrue(all(not (5 < x < 25 and 4 < y < 12) for x, y in poles))


class SpanRuleV2Tests(unittest.TestCase):
    def wired(self, key, coords, **props):
        return way(key, coords, trolleyWire=True, trolleyWireTag="yes", **props)

    def spans(self, features):
        return [f for f in features if f["properties"]["kind"] == "wireSpan"]

    def centres(self, features):
        out = []
        for f in self.spans(features):
            (x0, y0), (x1, y1) = (FRAME.to(c) for c in f["geometry"]["coordinates"][:2])
            out.append(((x0 + x1) / 2, (y0 + y1) / 2))
        return sorted(out)

    def test_pieces_of_one_street_keep_one_rhythm(self):
        pieces = [self.wired(f"p{i}", [(i * 50, 0), (i * 50 + 50, 0)]) for i in range(3)]
        report = build_spans(pieces, [], [], BBOX)
        xs = [x for x, _ in self.centres(pieces)]
        self.assertTrue(all(b - a >= 24 for a, b in zip(xs, xs[1:])), xs)
        self.assertEqual(len(xs), 5)  # 150 m as one run: five spans 30 m apart, not two per 50 m piece

    def test_a_span_moves_to_a_lamp_column_within_15_m(self):
        features = [self.wired("w", [(0, 0), (30, 0)])]
        report = build_spans(features, [lamp("L", 27, 6.0)], [], BBOX)
        (span,) = self.spans(features)
        anchors = {a["side"]: a for a in span["properties"]["anchors"]}
        self.assertEqual((anchors["left"]["type"], anchors["left"]["ref"]), ("lamp column", "L"))
        self.assertEqual(report["spans moved to a column"], 1)

    def test_a_tall_surveyed_signal_support_carries_a_span_and_a_short_one_does_not(self):
        def support(key, x, y, height):
            return dict(type="Feature", id=key, geometry=dict(type="Point", coordinates=FRAME.back((x, y))),
                        properties=dict(kind="signalSupport", height_m=height, heightEvidence="Observed height class"))
        tall = [self.wired("w", [(0, 0), (30, 0)]), support("S6", 15, 6.0, 6.0)]
        build_spans(tall, [], [], BBOX)
        types = {a["type"] for a in self.spans(tall)[0]["properties"]["anchors"]}
        self.assertIn("signal support", types)
        short = [self.wired("w", [(0, 0), (30, 0)]), support("S4", 15, 6.0, 4.0)]
        build_spans(short, [], [], BBOX)
        self.assertNotIn("signal support", {a["type"] for a in self.spans(short)[0]["properties"]["anchors"]})

    def test_a_short_piece_at_a_junction_has_no_span_of_its_own(self):
        # A 20 m turning link out of the junction, not continuing the approach (60 degrees off its line).
        features = [self.wired("approach", [(-200, 0), (0, 0)]), self.wired("onward", [(0, 0), (200, 0)]),
                    self.wired("piece", [(0, 0), (10, 17.3)]), way("side", [(0, 0), (0, -100)])]
        report = build_spans(features, [], [], BBOX)
        self.assertEqual(report["junction pieces without a span of their own"], 1)
        self.assertFalse([f for f in self.spans(features) if f["properties"]["way"] == "piece"])


class DualCarriagewayTests(unittest.TestCase):
    def test_one_span_crosses_both_carriageways(self):
        east = way("east", [(-100, -6), (100, -6)], width=7.0, trolleyWire=True, trolleyWireTag="yes",
                   motorDirections=[True, False])
        west = way("west", [(100, 6), (-100, 6)], width=7.0, trolleyWire=True, trolleyWireTag="yes",
                   motorDirections=[True, False])
        features = [east, west]
        report = build_spans(features, [], [], BBOX)
        spans = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        poles = [FRAME.to(f["geometry"]["coordinates"]) for f in features if f["properties"]["kind"] == "wirePole"]
        self.assertEqual(len(spans), 6)  # 200 m: six spans across both, not twelve
        self.assertEqual(report["spans across a dual carriageway"], 6)
        self.assertTrue(all(abs(y) > 9 for _, y in poles), poles)  # poles at the outer kerbs, none in the median


class SpanCapTests(unittest.TestCase):
    def wired(self, key, coords, **props):
        return way(key, coords, trolleyWire=True, trolleyWireTag="yes", **props)

    def spans(self, features):
        return [f for f in features if f["properties"]["kind"] == "wireSpan"]

    def test_the_second_lamp_far_along_is_not_taken_so_the_span_stays_square(self):
        features = [self.wired("w", [(0, 0), (30, 0)], width=7.0)]
        report = build_spans(features, [lamp("A", 15, 5.0), lamp("B", 20, -5.0)], [], BBOX)
        (span,) = self.spans(features)
        anchors = {a["side"]: a for a in span["properties"]["anchors"]}
        self.assertEqual((anchors["left"]["type"], anchors["left"]["height_m"]), ("lamp column", 8))
        self.assertEqual(anchors["right"]["type"], "freestanding pole")
        self.assertLessEqual(span["properties"]["skew_deg"], 20)
        self.assertLessEqual(report["skew max deg"], 20)

    def test_a_dual_carriageway_too_wide_for_one_span_keeps_two(self):
        # Two 14 m carriageways 18 m apart: one span over both would be 32 m with no middle support.
        east = self.wired("east", [(-100, -9), (100, -9)], width=14.0, motorDirections=[True, False])
        west = self.wired("west", [(100, 9), (-100, 9)], width=14.0, motorDirections=[True, False])
        features = [east, west]
        report = build_spans(features, [], [], BBOX)
        self.assertGreater(report["dual carriageways over the span cap, spanned separately"], 0)
        self.assertEqual(report.get("spans across a dual carriageway", 0), 0)
        self.assertLessEqual(report["span length max m"], 30)

    def test_a_pole_beside_a_column_is_the_column(self):
        # A narrow street: the cap keeps the anchor search within about 1 m along, the lamp stands 1.3 m along
        # from where the pole would go; the lamp carries the span instead of a second pole beside it.
        features = [self.wired("w", [(0, 0), (12, 0)], width=3.0)]
        report = build_spans(features, [lamp("L", 7.3, 2.0)], [], BBOX)
        poles = [FRAME.to(f["geometry"]["coordinates"]) for f in features if f["properties"]["kind"] == "wirePole"]
        self.assertTrue(all(math.dist(p, (7.3, 2.0)) > 1.5 for p in poles))
        types = {a["type"] for a in self.spans(features)[0]["properties"]["anchors"]}
        self.assertIn("lamp column", types)

    def test_spacing_figures_are_reported(self):
        features = [self.wired("w", [(0, 0), (200, 0)])]
        report = build_spans(features, [], [], BBOX)
        self.assertAlmostEqual(report["spacing median m"], 35, delta=0.5)
        self.assertLessEqual(report["spacing max gap m"], 35)


class SuspendedLampTests(unittest.TestCase):
    def test_a_lamp_over_the_carriageway_marks_a_span(self):
        features = [way("w", [(0, 0), (120, 0)], width=10.0, trolleyWire=True, trolleyWireTag="yes")]
        report = build_spans(features, [lamp("hung", 44, 0.3, style="pendant", height=8)], [], BBOX)
        spans = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        through = [f for f in spans if f["properties"].get("suspendedLamp") == "hung"]
        self.assertEqual(len(through), 1)
        (x0, _), (x1, _) = (FRAME.to(c) for c in through[0]["geometry"]["coordinates"][:2])
        self.assertAlmostEqual((x0 + x1) / 2, 44, delta=0.5)
        self.assertEqual(report["spans through a suspended lamp"], 1)
        self.assertTrue(through[0]["properties"]["position"].startswith("Observed"))


class SpanCheckTests(unittest.TestCase):
    def test_spans_through_buildings_and_rosettes_off_their_wall_are_reported(self):
        features = [way("w", [(0, 0), (30, 0)], width=8.0, trolleyWire=True, trolleyWireTag="yes")]
        # Facades 3 m behind both kerbs: rosettes; a third building straddles the street: the wire runs through it.
        report = build_spans(features, [], [building(-10, 7, 40, 20), building(-10, -20, 40, -7),
                                            building(13, -6, 17, 6)], BBOX)
        self.assertEqual(report["spans crossing a building footprint"], 1)
        self.assertGreater(report["span through a building, max m"], 5)
        self.assertLess(report["rosette to wall, max m"], 0.05)


class ReviewDecisionTests(unittest.TestCase):
    def wired(self, key, coords, **props):
        return way(key, coords, trolleyWire=True, trolleyWireTag="yes", **props)

    def test_an_open_corner_takes_a_tall_column_up_to_its_reach_and_a_built_street_does_not(self):
        rules = {"open_corner_reach_m": 9.0}
        features = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        report = build_spans(features, [lamp("far", 15, 11.0)], [], BBOX, rules)  # 7 m beyond the kerb, no facade
        self.assertEqual(report.get("lamp column"), 1)
        built = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        report = build_spans(built, [lamp("far", 15, 11.0)], [building(-10, 12, 40, 30), building(-10, -30, 40, -12)],
                             BBOX, rules)
        self.assertIsNone(report.get("lamp column"))

    def test_a_pole_within_5_m_of_a_tall_column_on_its_side_is_that_column(self):
        rules = {"beside_column_m": 5.0}
        features = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        # The column stands 4.5 m beyond the kerb: outside the 3 m reach, inside the 5 m merge.
        report = build_spans(features, [lamp("L", 15, 8.5)], [], BBOX, rules)
        self.assertEqual(report["poles replaced by the column beside them"], 1)

    def test_a_wire_that_would_run_through_a_building_ends_at_its_facade(self):
        features = [self.wired("w", [(0, 0), (30, 0)], width=8.0)]
        # A pole would stand at the north kerb; a building corner juts into the line between the road and the pole.
        report = build_spans(features, [], [building(13, 4.2, 17, 4.4)], BBOX)
        spans = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        types = {a["side"]: a["type"] for a in spans[0]["properties"]["anchors"]}
        self.assertEqual(types["left"], "facade rosette")
        self.assertEqual(report.get("spans crossing a building footprint", 0), 0)
        self.assertEqual(report["span ends moved to a facade they crossed"], 1)


class SpanLengthCapTests(unittest.TestCase):
    def test_a_far_open_corner_column_that_would_make_the_span_too_long_gives_way_to_a_pole(self):
        features = [way("w", [(0, 0), (30, 0)], width=16.0, trolleyWire=True, trolleyWireTag="yes")]
        # Kerbs at +-8 m; columns 8.5 m beyond each kerb: a 33 m span, over the 30 m cap.
        report = build_spans(features, [lamp("N", 15, 16.5), lamp("S", 15, -16.5)], [], BBOX, {"open_corner_reach_m": 9.0})
        (span,) = [f for f in features if f["properties"]["kind"] == "wireSpan"]
        (a, b) = (FRAME.to(c) for c in span["geometry"]["coordinates"])
        self.assertLessEqual(math.dist(a, b), 30.0)
        self.assertEqual(report["far columns left for a pole under the span cap"], 1)
        self.assertEqual(report.get("span ends moved to a facade they crossed", 0), 0)


class DeckColumnTests(unittest.TestCase):
    def test_a_column_on_the_deck_carries_the_span_instead_of_leaving_it_unresolved(self):
        deck = way("d", [(0, 0), (30, 0)], width=24.0, kind="bridge", bridge=True, trolleyWire=True, trolleyWireTag="yes")
        # Globe clusters on the deck at 7 m either side of the centre line (the deck is 24 m wide with pavements).
        report = build_spans([deck], [lamp("N", 15, 7.0, style="globe-cluster", height=7.8),
                                      lamp("S", 15, -7.0, style="globe-cluster", height=7.8)], [], BBOX)
        self.assertEqual(report.get("spans through a suspended lamp", 0), 0)
        self.assertEqual(report.get("unresolved: deck without a lamp column", 0), 0)
        self.assertEqual(report["lamp column"], 2)
        self.assertEqual(report["deck span ends on a deck column"], 2)
