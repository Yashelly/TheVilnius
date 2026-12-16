import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from urllib.request import urlopen
import zlib

from harness import bench

NODE_READY = shutil.which("node") and (bench.GAME / "node_modules" / "pngjs").is_dir()


def write_png(path, width, height, pixel):
    """Minimal RGBA PNG writer; pixel(x, y) returns a 4-tuple."""
    rows = b"".join(b"\x00" + bytes(c for x in range(width) for c in pixel(x, y)) for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def compare(self, **extra):
        args = argparse.Namespace(ref=self.tmp / "ref", new=self.tmp / "new", name="t",
                                  summary=self.tmp / "summary.json", diff=self.tmp / "worst.png",
                                  tolerance=2, max_share=0.001, **extra)
        code = bench.shots_compare(args)
        return code, json.loads((self.tmp / "summary.json").read_text())

    @unittest.skipUnless(NODE_READY, "node and game/node_modules are required")
    def test_noise_passes_and_real_change_fails(self):
        base = lambda x, y: (x % 256, y % 256, 90, 255)
        write_png(self.tmp / "ref/pilot/1x/overview.png", 40, 50, base)
        write_png(self.tmp / "new/pilot/1x/overview.png", 40, 50, lambda x, y: (min(255, x % 256 + 2), y, 90, 255))
        write_png(self.tmp / "ref/pilot/1x/bridge.png", 40, 50, base)
        # 3 of 2,000 pixels (0.15%) change by 3/255: over the 0.1% limit.
        write_png(self.tmp / "new/pilot/1x/bridge.png", 40, 50,
                  lambda x, y: (x, y, 93 if (x, y) in {(0, 0), (1, 0), (2, 0)} else 90, 255))
        code, summary = self.compare()
        self.assertEqual(code, 1)
        images = {i["file"]: i for i in summary["images"]}
        self.assertTrue(images["pilot/1x/overview.png"]["pass"])
        self.assertEqual(images["pilot/1x/overview.png"]["max_channel_delta"], 2)
        self.assertEqual(images["pilot/1x/bridge.png"]["differing_pixels"], 3)
        self.assertFalse(images["pilot/1x/bridge.png"]["pass"])
        self.assertEqual(summary["worst"]["file"], "pilot/1x/bridge.png")
        self.assertTrue((self.tmp / "worst.png").is_file())

    @unittest.skipUnless(NODE_READY, "node and game/node_modules are required")
    def test_missing_image_fails_and_identical_set_passes(self):
        write_png(self.tmp / "ref/a/1x/x.png", 8, 8, lambda x, y: (1, 2, 3, 255))
        write_png(self.tmp / "new/a/1x/x.png", 8, 8, lambda x, y: (1, 2, 3, 255))
        code, summary = self.compare()
        self.assertEqual((code, summary["pass"], summary["identical_images"]), (0, True, 1))
        write_png(self.tmp / "ref/a/1x/y.png", 8, 8, lambda x, y: (1, 2, 3, 255))
        code, summary = self.compare()
        self.assertEqual((code, summary["missing"]), (1, ["a/1x/y.png"]))


class HarnessTest(unittest.TestCase):
    def test_manifest_hashes_every_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_png(root / "1x/a.png", 2, 2, lambda x, y: (0, 0, 0, 255))
            (root / "1x/presets.json").write_text("{}")
            files = bench.manifest(root)
            self.assertEqual(list(files), ["1x/a.png"])
            self.assertEqual(files["1x/a.png"]["sha256"], bench.sha256(root / "1x/a.png"))

    def test_viewer_stale_follows_source_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp)
            (game / "src").mkdir()
            (game / "src/main.js").write_text("")
            self.assertTrue(bench.viewer_stale(game))
            (game / "dist").mkdir()
            (game / "dist/index.html").write_text("")
            os.utime(game / "src/main.js", (1, 1))
            self.assertFalse(bench.viewer_stale(game))
            os.utime(game / "src/main.js", None)
            os.utime(game / "dist/index.html", (1, 1))
            self.assertTrue(bench.viewer_stale(game))

    def test_server_serves_viewer_and_scene(self):
        if not (bench.GAME / "dist" / "index.html").is_file():
            self.skipTest("game/dist is not built")
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp).resolve() / "area"
            bundle.mkdir()
            (bundle / "scene.json").write_text('{"ok": true}')
            with bench.serve(bundle) as url:
                self.assertIn("scene=/generated/area/scene.json", url)
                origin = url.split("/?", 1)[0]
                self.assertIn(b"<html", urlopen(url).read().lower())
                self.assertEqual(json.load(urlopen(origin + "/generated/area/scene.json")), {"ok": True})

    def test_cli_registers_commands(self):
        result = subprocess.run([str(bench.ROOT / "city"), "shots-compare", "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--max-share", result.stdout)


if __name__ == "__main__":
    unittest.main()


class ThrottleArgsTest(unittest.TestCase):
    def parse(self, *argv):
        parser = argparse.ArgumentParser()
        bench.add_commands(parser.add_subparsers(dest="command"))
        return parser.parse_args(["bench", "pilot", *argv])

    def test_throttle_flags_reach_the_script(self):
        args = self.parse("--throttle", "10", "--start", "default", "--runs", "2")
        self.assertEqual(bench.throttle_options(args),
                         ["--throttle", "10", "--latency", "40", "--start", "default", "--runs", "2", "--encoding", "cf"])
        self.assertEqual(bench.throttle_options(self.parse("--throttle", "0", "--encoding", "gzip")),
                         ["--throttle", "0", "--latency", "40", "--start", "overview", "--runs", "3", "--encoding", "gzip"])

    def test_without_throttle_the_frame_loop_runs(self):
        self.assertEqual(bench.throttle_options(self.parse()), [])
        with self.assertRaises(ValueError):
            bench.throttle_options(self.parse("--throttle", "-1"))

    def test_hlod_mode_reads_the_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "scene.json"
            scene.write_text(json.dumps({"hlod": {"parents": {"L1:0,0": {}}}}))
            self.assertEqual(bench.hlod_mode(Path(tmp)), "baked")
            scene.write_text(json.dumps({"tiles": []}))
            self.assertEqual(bench.hlod_mode(Path(tmp)), "runtime")


PROXY_SCRIPT = """
import http from 'node:http';
import zlib from 'node:zlib';
import {startThrottle} from %s;
const [target, encoding] = process.argv.slice(1);
const proxy = await startThrottle(target, {encoding, latencyMs: 0});
const get = (path, accept) => new Promise((resolve, reject) => http.get(proxy.origin + path,
  {headers: {'accept-encoding': accept}}, res => {
    const body = [];
    res.on('data', d => body.push(d));
    res.on('end', () => resolve({encoding: res.headers['content-encoding'] ?? null, type: res.headers['content-type'],
      wire: Buffer.concat(body).length}));
  }).on('error', reject));
const out = {};
for (const [name, accept] of [['scene.json', 'gzip, deflate, br, zstd'], ['scene.json', 'gzip, br'],
  ['scene.json', 'gzip'], ['grid.bin', 'gzip, deflate, br, zstd'], ['image.png', 'gzip, br, zstd']])
  out[name + ' ' + accept] = await get('/generated/area/' + name, accept);
out.requests = proxy.requests.map(r => [r.encoding, r.wireBytes, r.decodedBytes]);
await proxy.close();
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE_READY and (bench.GAME / "dist" / "index.html").is_file(), "node and game/dist are required")
class ThrottleEncodingTest(unittest.TestCase):
    def run_proxy(self, encoding):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp).resolve() / "area"
            bundle.mkdir()
            (bundle / "scene.json").write_text(json.dumps({"rows": [{"id": i, "name": "street"} for i in range(2000)]}))
            (bundle / "grid.bin").write_bytes(bytes(40000))
            (bundle / "image.png").write_bytes(bytes(30000))
            module = json.dumps((bench.SCRIPTS / "lib" / "throttle.mjs").as_uri())
            with bench.serve(bundle) as url:
                origin = url.split("/?", 1)[0]
                result = subprocess.run(["node", "--input-type=module", "-e", PROXY_SCRIPT % module, origin + "/",
                                         encoding], capture_output=True, text=True, check=True, cwd=bench.GAME)
        return json.loads(result.stdout)

    def test_cf_mode_follows_the_public_site(self):
        out = self.run_proxy("cf")
        raw = len(json.dumps({"rows": [{"id": i, "name": "street"} for i in range(2000)]}))
        self.assertEqual(out["scene.json gzip, deflate, br, zstd"]["encoding"], "zstd")
        self.assertEqual(out["scene.json gzip, br"]["encoding"], "br")
        self.assertEqual(out["scene.json gzip"]["encoding"], "gzip")
        # Cloudflare does not compress application/octet-stream or images.
        self.assertEqual(out["grid.bin gzip, deflate, br, zstd"], {"encoding": None, "type": "application/octet-stream",
                                                                  "wire": 40000})
        self.assertIsNone(out["image.png gzip, br, zstd"]["encoding"])
        self.assertLess(out["scene.json gzip, deflate, br, zstd"]["wire"], raw / 5)
        self.assertEqual([r[2] for r in out["requests"]], [raw, raw, raw, 40000, 30000])

    def test_gzip_mode_passes_the_preview_server_through(self):
        out = self.run_proxy("gzip")
        self.assertEqual(out["scene.json gzip, deflate, br, zstd"]["encoding"], "gzip")
        self.assertIsNone(out["grid.bin gzip, deflate, br, zstd"]["encoding"])
        out = self.run_proxy("none")
        self.assertIsNone(out["scene.json gzip, deflate, br, zstd"]["encoding"])


MOMENTS_SCRIPT = """
import {coldLoadMoments} from %s;
const deliveries = [[1100, 1000], [1600, 500], [2500, 4000], [4100, 2000]];
const bytesBefore = time => deliveries.reduce((sum, [at, n]) => at <= time ? sum + n : sum, 0);
const page = {origin: 1000, marks: {'first-frame': 300.4, playable: 1200, 'complete-frame': 3000, 'scene-ready': 3050.6},
  steps: [{step: 'Playable', ms: 1210}], longTasks: [[900, 80], [1300, 40], [2000, 120], [3100, 70]]};
const old = {origin: 1000, marks: {'first-frame': 3000, 'scene-ready': 3050}, steps: [{step: 'Playable', ms: 1210}], longTasks: []};
console.log(JSON.stringify({now: coldLoadMoments(page, bytesBefore), old: coldLoadMoments(old, bytesBefore)}));
"""


@unittest.skipUnless(NODE_READY, "node and game/node_modules are required")
class ColdLoadMomentsTest(unittest.TestCase):
    def test_first_frame_playable_and_scene_ready_with_bytes_before_each(self):
        module = json.dumps((bench.SCRIPTS / "lib" / "cold-load.mjs").as_uri())
        result = subprocess.run(["node", "--input-type=module", "-e", MOMENTS_SCRIPT % module], capture_output=True,
                                text=True, check=True, cwd=bench.GAME)
        out = json.loads(result.stdout)
        now = out["now"]
        self.assertEqual((now["first_frame_ms"], now["playable_ms"], now["complete_frame_ms"], now["scene_ready_ms"]),
                         (300, 1200, 3000, 3051))
        self.assertEqual((now["bytes_before_first_frame"], now["bytes_before_playable"], now["bytes_before_scene_ready"]),
                         (1000, 1500, 5500))
        # Long tasks that start between playable and scene-ready; the count is of those over 50 ms.
        self.assertEqual(now["long_tasks_after_playable"], [[1300, 40], [2000, 120]])
        self.assertEqual(now["long_tasks_after_playable_over_50"], 1)
        # A viewer without the playable mark: the game view's 'Playable' load step.
        self.assertEqual(out["old"]["playable_ms"], 1210)
        self.assertIsNone(out["old"]["complete_frame_ms"])


class LoadOptionsTest(unittest.TestCase):
    def parse(self, *argv):
        parser = argparse.ArgumentParser()
        bench.add_commands(parser.add_subparsers(dest="command"))
        return parser.parse_args(list(argv))

    def test_playable_shot_and_initial_capture_flags(self):
        args = self.parse("bench", "pilot", "--throttle", "10", "--playable-shot", "shots")
        options = bench.throttle_options(args)
        self.assertEqual(options[-2], "--playable-shot")
        self.assertTrue(Path(options[-1]).is_absolute())
        self.assertTrue(self.parse("shots", "pilot", "--out", "x", "--initial").initial)
        self.assertFalse(self.parse("shots", "pilot", "--out", "x").initial)
