import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("derive_transit_joins", ROOT / "scripts/derive-transit-joins.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def fixture():
    # A bent, connected path between distinct endpoints, with a second route in reverse order.
    return {
        "patterns": [
            {"shape": "out", "matches": [[0, 0]], "stops": []},
            {"shape": "back", "matches": [[0, 0], [100, 0]], "stops": []},
        ],
        "shapes": {
            "out": [[25.0, 54.7, 0], [25.001, 54.7005, 65], [25.002, 54.7, 130]],
            "back": [[25.002, 54.7, 0], [25.001, 54.7, 65], [25.0, 54.7, 130]],
        },
        "trips": [
            ["a", "r", "bus", "", 0, [0, 10, 20, 30], "block"],
            ["b", "r", "bus", "", 1, [40, 50, 60, 70], "block"],
        ],
    }


class TransitJoinTests(unittest.TestCase):
    def test_derives_network_polyline_with_endpoints_and_sha(self):
        data = fixture()
        raw = json.dumps(data).encode()
        result = MODULE.derive(data, raw)
        self.assertEqual(result["transitSha256"], hashlib.sha256(raw).hexdigest())
        points = result["joins"]["0:1"]
        self.assertEqual(points[0], [25.0, 54.7])
        self.assertEqual(points[-1], [25.002, 54.7])
        self.assertGreaterEqual(len(points), 3)
        self.assertEqual(result["unresolved"], [])
        self.assertEqual(result["fallback"], ["0:1"])

    def test_interior_stop_matches_are_graph_nodes_even_for_block_zero(self):
        data = fixture()
        data["patterns"][0]["matches"] = [[33, 0]]
        for trip in data["trips"]:
            trip[-1] = 0
        result = MODULE.derive(data, json.dumps(data).encode())
        self.assertEqual(result["unresolved"], [])
        self.assertEqual(result["joins"]["0:1"][0], MODULE.point_at(data["shapes"]["out"], 33))

    def test_cli_writes_json_stdout_from_one_positional_input(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "fixture.json"
            source.write_text(json.dumps(fixture()))
            run = subprocess.run([sys.executable, str(ROOT / "scripts/derive-transit-joins.py"), str(source)],
                                 text=True, capture_output=True, check=True)
        self.assertIn("0:1", json.loads(run.stdout)["joins"])

    def test_unreachable_endpoints_are_reported_with_coordinates(self):
        data = fixture()
        data["shapes"]["back"] = [[25.1, 54.7, 0], [25.101, 54.7, 100]]
        raw = json.dumps(data).encode()
        result = MODULE.derive(data, raw)
        self.assertNotIn("0:1", result["joins"])
        self.assertEqual(result["unresolved"][0]["key"], "0:1")
        self.assertEqual(len(result["unresolved"][0]["from"]), 2)
        self.assertEqual(len(result["unresolved"][0]["to"]), 2)


if __name__ == "__main__":
    unittest.main()
