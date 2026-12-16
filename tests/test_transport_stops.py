import unittest
from shapely import STRtree
from shapely.geometry import LineString
from harness.transport_stops import Carriageways, PROJECT, merge_schedule, record, state


class StopTests(unittest.TestCase):
    def setUp(self):
        self.roads = Carriageways.__new__(Carriageways)
        self.roads.axes = [LineString([PROJECT(25.28, 54.686), PROJECT(25.28, 54.69)])]
        self.roads.tree = STRtree(self.roads.axes)

    def test_match_respects_platform_side_and_keeps_source_codes(self):
        north = [25.27992, 54.688]
        opposite = [25.28009, 54.688]
        stops = [record("register-a", north, platformCode="0123", name="Test")]
        feed = record("gtfs-a", opposite, platformCode="123", name="Test", gtfsId="A",
                      direction="Centre", serviceDate="2026-12-04", routes=["1G"], modes=["bus"])
        merge_schedule(stops, [feed], self.roads)
        self.assertEqual(len(stops), 2)
        self.assertEqual(feed["properties"]["matchReview"], ["register-a"])
        feed["geometry"]["coordinates"] = north
        stops.pop()
        merge_schedule(stops, [feed], self.roads)
        self.assertEqual(len(stops), 1)
        self.assertEqual(stops[0]["properties"]["gtfsId"], "A")
        self.assertEqual(stops[0]["properties"]["platformCode"], "0123")

    def test_equipment_lifecycle(self):
        for raw, expected in [(None,"unknown"), ("  ","unknown"), ("Yra","yes"), ("Nėra","no"),
                              ("Reikalingas remontas","yes"), ("Perspektyvinė 2024","planned")]:
            self.assertEqual(state(raw), expected)
