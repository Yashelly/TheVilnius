import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import scene_assets  # noqa: E402


def make_zip(path, files):
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


class SceneAssetsTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = self.root / "store"
        self.store.mkdir()
        self.lock = self.root / "scene.lock.json"
        self.lock.write_text(json.dumps({"version": 1, "release": "scene-test", "source": None, "assets": []}))
        archive = make_zip(self.store / "vilnius-tiles.zip", {"scene.json": b'{"v":3}\n', "near-ground/ng-0_0-x.bin": b"map"})
        self.entry, self.named = scene_assets.lock_archive(archive, "generated/vilnius-tiles", None, self.lock)

    def tearDown(self):
        self.temp.cleanup()

    def test_lock_names_the_archive_by_its_hash_and_records_size(self):
        data = self.named.read_bytes()
        self.assertEqual(self.named.name, f"vilnius-tiles-{hashlib.sha256(data).hexdigest()[:16]}.zip")
        lock = scene_assets.read_lock(self.lock)
        self.assertEqual(lock["assets"], [{"name": self.named.name, "target": "generated/vilnius-tiles",
                                           "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}])
        # Locking again for the same folder replaces the entry, never adds a second one.
        again = make_zip(self.store / "vilnius-tiles.zip", {"scene.json": b'{"v":3,"x":1}\n'})
        scene_assets.lock_archive(again, "generated/vilnius-tiles", None, self.lock)
        self.assertEqual(len(scene_assets.read_lock(self.lock)["assets"]), 1)

    def test_fetch_verifies_and_unpacks(self):
        dest = self.root / "dist"
        scene_assets.fetch(str(self.store), dest, None, self.lock)
        self.assertEqual((dest / "generated/vilnius-tiles/scene.json").read_bytes(), b'{"v":3}\n')
        self.assertEqual((dest / "generated/vilnius-tiles/near-ground/ng-0_0-x.bin").read_bytes(), b"map")

    def test_a_changed_byte_or_a_missing_archive_stops_the_fetch(self):
        data = bytearray(self.named.read_bytes())
        data[-30] ^= 1
        self.named.write_bytes(bytes(data))
        with self.assertRaises(ValueError):
            scene_assets.fetch(str(self.store), self.root / "dist", None, self.lock)
        self.named.unlink()
        with self.assertRaises(FileNotFoundError):
            scene_assets.fetch(str(self.store), self.root / "dist", None, self.lock)
        self.assertEqual(scene_assets.main(["fetch", "--source", str(self.store), "--dest", str(self.root / "dist"),
                                            "--lock", str(self.lock)]), 1)

    def test_lock_refuses_targets_outside_generated_and_names_without_hash(self):
        lock = json.loads(self.lock.read_text())
        lock["assets"][0]["target"] = "../outside"
        self.lock.write_text(json.dumps(lock))
        with self.assertRaises(ValueError):
            scene_assets.read_lock(self.lock)
        lock["assets"][0]["target"] = "generated/vilnius-tiles"
        lock["assets"][0]["name"] = "vilnius-tiles.zip"
        self.lock.write_text(json.dumps(lock))
        with self.assertRaises(ValueError):
            scene_assets.read_lock(self.lock)

    def test_an_archive_entry_cannot_escape_its_folder(self):
        bad = make_zip(self.store / "evil.zip", {"../escape.txt": b"x"})
        with self.assertRaises(ValueError):
            scene_assets.unpack(bad, self.root / "dist" / "generated" / "x")

    def test_pack_folder_is_deterministic(self):
        folder = self.root / "massing"
        (folder / "sub").mkdir(parents=True)
        (folder / "massing.json").write_text("{}")
        (folder / "sub" / "a.bin").write_bytes(b"abc")
        one = scene_assets.pack_folder(folder, self.root / "one.zip").read_bytes()
        two = scene_assets.pack_folder(folder, self.root / "two.zip").read_bytes()
        self.assertEqual(one, two)


if __name__ == "__main__":
    unittest.main()
