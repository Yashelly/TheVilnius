import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

spec = importlib.util.spec_from_file_location("stage_scene", Path(__file__).parents[1] / "scripts/stage-game-scene.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class StageSceneTest(unittest.TestCase):
    def make(self, root, duration):
        def write(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(module.encoded(data))
            return module.digest(path.read_bytes())
        scene = {"base": {"file": "ground.json"}, "metrics": {"tile_geometry": {
            "seconds": duration, "leaves": {"1,1": {"ms": duration * 1000, "vertices": 123}}}}}
        scene["layers"] = {"global": {"metrics": {"bytes": len(module.encoded(scene["metrics"])) - 1}}}
        original = module.digest(module.encoded(scene))
        facts = root / "example-facts"
        sha = write(facts / "sources.json", {"scene": {"sha256": original}})
        pointer = write(facts / "manifest.json", {"sources": {"sha256": sha}, "scene": {"sha256": original}})
        scene["facts"] = {"file": "../example-facts/manifest.json", "sha256": pointer}
        write(root / "example-tiles/scene.json", scene)
        massing = root / "example-massing"
        index = {"ground": {"base": "ground.json", "bundle": str(root)}}
        hash_ = module.digest(module.encoded(index))
        file = f"massing-{hash_[:16]}.json"
        write(massing / file, index)
        write(massing / "massing.json", {"sha256": hash_, "file": file})
        write(massing / "stages.json", {"seconds": duration})

    def test_only_content_participates_in_the_staged_hash(self):
        with TemporaryDirectory() as tmp:
            files = []
            for duration in (2, 1000):
                src, dst = Path(tmp) / str(duration), Path(tmp) / f"out{duration}"
                self.make(src, duration)
                module.stage(src, dst, "example")
                files.append({f.relative_to(dst): hashlib.sha256(f.read_bytes()).digest()
                              for f in dst.rglob("*") if f.is_file()})
                self.assertFalse((dst / "example-massing/stages.json").exists())
                summary = json.loads((dst / "example-tiles/scene.json").read_bytes())
                self.assertEqual(summary["metrics"]["tile_geometry"]["leaves"]["1,1"], {"vertices": 123})
                self.assertEqual(summary["layers"]["global"]["metrics"]["bytes"], len(module.encoded(summary["metrics"])) - 1)
                self.assertIn("seconds", (src / "example-tiles/scene.json").read_text())
                with self.assertRaises(FileExistsError):
                    module.stage(src, dst, "example")
                (src / "example-facts/sources.json").write_text("{}")
                with self.assertRaisesRegex(ValueError, "Stale"):
                    module.stage(src, src.parent / "invalid", "example")
            self.assertEqual(*files)
