import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from harness.area_pipeline import AREA
from harness.signal_supports import Frame
from harness.stages import Slots

FRAME = Frame(25.28, 54.69)
BBOX = (*FRAME.back((-400, -400)), *FRAME.back((400, 400)))


def ll(*coords):
    return [FRAME.back(c) for c in coords]


class StubContext:
    def __init__(self, directory, config):
        self.directory, self.config, self.bbox = Path(directory), config, BBOX

    def reference(self, name):
        return self.directory / name

    def fetch(self, key, url):
        if key.endswith("gtfs.zip"):
            return self.directory / "gtfs.zip"
        name = "arms.json" if "signal-arms" in key else "supports.json"
        return self.directory / name


def run(name, state, context):
    stage = next(s for s in AREA.stages if s.name == name)
    stage.fn(context, Slots(state, stage.reads, stage.writes), None)


class StageTests(unittest.TestCase):
    def test_the_three_stages_on_a_small_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "inventory.json").write_text(json.dumps({"sources": {"gtfs": {
                "key": "inventory/gtfs.zip", "url": "https://example.test/gtfs.zip", "terms": "test terms"}}}))
            (d / "city.json").write_text(json.dumps({
                "id": "test", "signal_supports": "https://example.test/MapServer/0",
                "signal_arms": "https://example.test/MapServer/15", "signal_support_terms": "test terms"}))
            lon, lat = FRAME.back((20, 7))
            (d / "supports.json").write_text(json.dumps({"features": [{"attributes": {
                "GUID": "{S}", "GlobalID": "{G}", "OBJECTID": 1, "statusas": 4, "atmesta": 2, "demontavimo_data": None,
                "patvirtinimas": 1, "aukstis": 3, "ilgis": 0, "spalva": 1, "tipas": 1}, "geometry": {"x": lon, "y": lat}}]}))
            (d / "arms.json").write_text(json.dumps({"features": []}))
            with zipfile.ZipFile(d / "gtfs.zip", "w") as z:
                z.writestr("routes.txt", "route_id,route_short_name,route_type\nT,12,800\n")
                z.writestr("trips.txt", "route_id,service_id,trip_id,shape_id\nT,s,t1,ts\n")
                z.writestr("shapes.txt", "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n" + "".join(
                    f"ts,{c[1]},{c[0]},{i}\n" for i, c in enumerate(ll((-300, 1), (300, 1)))))
            road = dict(type="Feature", id="w", geometry=dict(type="LineString", coordinates=ll((-300, 0), (300, 0))),
                        properties=dict(kind="road", highway="primary", width=10.0, motorDirections=[True, True],
                                        trolleyWire=False, trolleyWireTag=None))
            heads = [dict(type="Feature", id=f"municipal-signal-{k}", geometry=dict(type="Point", coordinates=FRAME.back(xy)),
                          properties=dict(kind="signal", purpose="Vehicle", bearing=90, support="{S}"))
                     for k, xy in (("a", (20, 7)), ("b", (20.3, 7.2)))]
            state = {"geography": {"type": "FeatureCollection", "features": [road, *heads]},
                     "_geo_metrics": {"sources": []}}
            context = StubContext(d, {"trolley_wires": {"gate": "fail"}, "live_transit_inventory": "inventory.json",
                                      "traffic_controls_file": "city.json"})
            run("trolley-wires", state, context)
            run("signal-supports", state, context)
            self.assertEqual(road["properties"]["trolleyWireEvidence"], "Derived")
            metrics = state["_geo_metrics"]
            self.assertEqual(metrics["trolleyWires"]["routes_failing"], 0)
            self.assertEqual(metrics["signalSupports"]["surveyed supports"], 1)
            self.assertEqual({s["name"] for s in metrics["sources"]},
                             {"Timetable feed (trolleybus shapes for derived wires)", "Municipal signal supports and arms"})
            state.update(metrics={"geography": metrics}, buildings={"features": []},
                         street_lighting={"features": []})
            run("wire-spans", state, context)
            kinds = [f["properties"]["kind"] for f in state["geography"]["features"]]
            self.assertEqual(kinds.count("wireSpan"), 18)
            self.assertEqual(kinds.count("signalSupport"), 1)
            self.assertEqual(metrics["trolleyWires"]["anchors"]["spans"], 18)

    def test_stages_do_nothing_without_configuration(self):
        state = {"geography": {"features": []}, "_geo_metrics": {"sources": []}, "metrics": {"geography": {}}}
        context = StubContext(".", {})
        for name in ("trolley-wires", "signal-supports", "wire-spans"):
            run(name, state, context)
        self.assertEqual(state["_geo_metrics"], {"sources": []})


if __name__ == "__main__":
    unittest.main()
