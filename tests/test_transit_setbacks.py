import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import transit_setbacks


SCENE = {
    "trafficNetwork": {"file": "traffic-network-0000000000000000.json", "sha256": "a" * 64},
    "liveTransit": {"file": "transit-0000000000000000.json", "sha256": "b" * 64, "models": []},
    "roadTraffic": {"version": 2},
    "clock": {"date": "2026-12-04"},
}


class TransitSetbackTests(unittest.TestCase):
    def test_scene_without_network_or_timetable_has_no_setbacks(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(transit_setbacks.derive(Path(directory), {**SCENE, "liveTransit": None}))
            self.assertIsNone(transit_setbacks.derive(Path(directory), {**SCENE, "trafficNetwork": None}))

    def test_without_node_the_game_computes_them(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch("shutil.which", return_value=None):
            self.assertIsNone(transit_setbacks.derive(Path(directory), SCENE))

    def test_stores_a_hashed_file_and_a_versioned_reference(self):
        document = {"version": 1, "algorithm": 1, "status": "Derived", "method": "m",
                    "inputs": {"trafficNetwork": "a" * 64, "liveTransit": "b" * 64},
                    "lanesAsked": 3, "lanes": [["lane-1", 7.25], ["lane-2", 6.5]]}
        result = subprocess.CompletedProcess([], 0, stdout=json.dumps(document), stderr="2 of 3 junction lanes")
        with tempfile.TemporaryDirectory() as directory, mock.patch("shutil.which", return_value="/usr/bin/node"), \
                mock.patch("subprocess.run", return_value=result) as run:
            reference = transit_setbacks.derive(Path(directory), SCENE)
            spec = run.call_args.args[0][-1]
            self.assertFalse(Path(spec).exists(), "the temporary build spec is removed")
            stored = json.loads((Path(directory) / reference["file"]).read_text())
        self.assertRegex(reference["file"], r"^transit-setbacks-[0-9a-f]{16}\.json$")
        self.assertEqual(stored["lanes"], document["lanes"])
        self.assertEqual((reference["version"], reference["algorithm"], reference["lanes"]), (1, 1, 2))
        self.assertEqual(reference["inputs"], document["inputs"])

    def test_command_adds_the_reference_and_replaces_an_old_file(self):
        document = {"version": 1, "algorithm": 1, "status": "Derived", "method": "m",
                    "inputs": {"trafficNetwork": "a" * 64, "liveTransit": "b" * 64},
                    "lanesAsked": 1, "lanes": [["lane-1", 7.25]]}
        result = subprocess.CompletedProcess([], 0, stdout=json.dumps(document), stderr="1 of 1 junction lanes")
        with tempfile.TemporaryDirectory() as directory, mock.patch("shutil.which", return_value="/usr/bin/node"), \
                mock.patch("subprocess.run", return_value=result):
            directory = Path(directory)
            (directory / "transit-setbacks-0123456789abcdef.json").write_text("{}")
            scene = {**SCENE, "other": [1, 2], "transitSetbacks": {"file": "transit-setbacks-0123456789abcdef.json"}}
            (directory / "scene.json").write_text(json.dumps(scene))
            transit_setbacks.command(mock.Mock(scene=str(directory)))
            written = json.loads((directory / "scene.json").read_text())
            self.assertFalse((directory / "transit-setbacks-0123456789abcdef.json").exists())
            self.assertTrue((directory / written["transitSetbacks"]["file"]).exists())
        self.assertEqual(written["other"], [1, 2])
        self.assertEqual(written["transitSetbacks"]["lanes"], 1)


if __name__ == "__main__":
    unittest.main()
