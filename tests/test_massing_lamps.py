import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from harness.massing_lamps import refresh, with_lamps
from harness.scene_tiles import Frame
from harness.street_atlas import store


class LampLayerTests(unittest.TestCase):
    def test_owner_coordinates_repeat_and_stale_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tiles, massing = root / "example-tiles", root / "example-massing"
            tiles.mkdir()
            massing.mkdir()
            origin = [25.255, 54.7]
            location = Frame(origin).unproject(.1, -500.3)
            lamp = dict(geometry=dict(coordinates=location), properties=dict(height=4.5, heads=[{}, {}]))
            unknown = dict(geometry=lamp["geometry"], properties=dict(height=None, heads=[]))
            tile = store(tiles, "tile", dict(street_lighting=[lamp, unknown], street_lighting_context=[lamp]))
            base = store(tiles, "base", {})
            entry = dict(file=tile["file"], column=-1, row=-1)
            scene = dict(origin=origin, tile_size_m=500, tiles=[entry], base=base)
            (tiles / "scene.json").write_text(json.dumps(scene))
            index = dict(version=1, leaf_size_m=500, origin=origin, ground=dict(sha256=base["sha256"]))
            pointer = store(massing, "massing", index)
            (massing / "massing.json").write_text(json.dumps(pointer))
            with patch("harness.massing_lamps.Ground") as ground:
                ground.return_value.dm.return_value = 9
                ref = refresh(tiles, massing, root / "first")
                self.assertEqual(ref["count"], 1)
                raw = (root / "first" / ref["file"]).read_bytes()
                self.assertEqual(struct.unpack("<hhhh", raw), (5001, 54, -3, -129))
                self.assertEqual(hashlib.sha256(raw).hexdigest(), ref["sha256"])
                self.assertEqual(ref, refresh(tiles, root / "first", root / "second"))
                with self.assertRaises(FileExistsError):
                    refresh(tiles, massing, root / "first")
                with self.assertRaisesRegex(ValueError, "ground"):
                    with_lamps(tiles, {}, dict(index, origin=[0, 0]))
                (tiles / tile["file"]).write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError, "Stale lamp tile"):
                    refresh(tiles, massing, root / "third")
        self.assertEqual(with_lamps(None, {}, {}), ({}, {}))
