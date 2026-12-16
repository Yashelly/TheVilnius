import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.street_atlas import prune, store


class AtlasPruneTest(unittest.TestCase):
    def build(self, directory, version):
        tiles = [store(directory, f"streets-{i}-0", [version, i]) for i in range(3)]
        detail = store(directory, "detail-pilot", {"v": version})
        scene = dict(
            tiles=tiles,
            graph=store(directory, "graph", {"g": version}),
            details=[dict(id="pilot", scene=detail["file"], sources=store(directory, "sources-pilot", [version]))],
        )
        (directory / "scene.json").write_text(json.dumps(scene))
        return scene

    def test_prunes_only_unreferenced_hashed_files(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            old = self.build(directory, 1)
            (directory / "inventory.json").write_text("{}")
            (directory / "street-coverage.json").write_text("{}")
            (directory / "notes-0123456789ABCDEF.json").write_text("{}")
            (directory / "graph-0123456789abcdef.json.tmp").write_text("{}")
            (directory / "nested-0123456789abcdef.json").mkdir()
            new = self.build(directory, 2)
            files = {p.name for p in directory.iterdir()}
            dry = prune(directory, dry_run=True)
            self.assertEqual(len(dry["stale"]), 6)
            self.assertEqual({p.name for p in directory.iterdir()}, files)
            result = prune(directory)
            self.assertEqual(result["stale"], dry["stale"])
            self.assertEqual(result["kept"], 6)
            self.assertGreater(result["bytes"], 0)
            remaining = {p.name for p in directory.iterdir()}
            self.assertTrue(all(t["file"] in remaining for t in new["tiles"]))
            self.assertFalse(any(t["file"] in remaining for t in old["tiles"]))
            for keep in ("inventory.json", "street-coverage.json", "scene.json", "notes-0123456789ABCDEF.json",
                         "graph-0123456789abcdef.json.tmp", "nested-0123456789abcdef.json"):
                self.assertIn(keep, remaining)
            self.assertEqual(prune(directory)["stale"], [])

    def test_identical_rebuild_keeps_everything(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            first = self.build(directory, 1)
            prune(directory)
            before = {p.name for p in directory.iterdir()}
            second = self.build(directory, 1)
            self.assertEqual(first, second)
            self.assertEqual(prune(directory)["stale"], [])
            self.assertEqual({p.name for p in directory.iterdir()}, before)

    def test_refuses_when_manifest_references_missing_file(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            self.build(directory, 1)
            scene = self.build(directory, 2)
            (directory / scene["graph"]["file"]).unlink()
            with self.assertRaises(ValueError):
                prune(directory)
            self.assertEqual(len(list(directory.glob("streets-*"))), 6)


if __name__ == "__main__":
    unittest.main()
