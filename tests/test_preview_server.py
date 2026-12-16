import gzip
import http.client
import json
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest

from harness.cli import IMMUTABLE, ViewerHandler, accepts_gzip, cache_policy


class QuietHandler(ViewerHandler):
    def log_message(self, *args):
        pass


class PreviewServerTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        root = Path(self.temp.name).resolve()
        viewer = root / "dist"
        (viewer / "assets").mkdir(parents=True)
        (viewer / "index.html").write_text("<!doctype html><title>t</title>" + " " * 400)
        (viewer / "assets" / "index-B0HsZJd9.js").write_text("console.log(1);" * 100)
        bundle = root / "generated" / "pilot"
        bundle.mkdir(parents=True)
        self.scene = json.dumps({"buildings": ["x" * 20] * 500}).encode()
        (bundle / "scene.json").write_bytes(self.scene)
        (bundle / "streets-1-2-0123456789abcdef.json").write_text("[]")
        (bundle / "terrain.bin").write_bytes(b"\0" * 100)
        self.baked = gzip.compress(b"VTHLOD01" + b"\0" * 400)
        (bundle / "hlod-l3-0--1-0123456789abcdef.bin").write_bytes(self.baked)
        handler = partial(QuietHandler, directory=str(viewer), terrain_dir=bundle.parent, initial="pilot")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.bundle = bundle

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def get(self, path, method="GET", **headers):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        conn.request(method, path, headers=headers)
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response, body

    def test_gzip_and_plain(self):
        response, body = self.get("/generated/pilot/scene.json", **{"Accept-Encoding": "gzip, br"})
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Encoding"), "gzip")
        self.assertEqual(response.getheader("Vary"), "Accept-Encoding")
        self.assertEqual(int(response.getheader("Content-Length")), len(body))
        self.assertEqual(gzip.decompress(body), self.scene)
        self.assertEqual(response.getheader("Cache-Control"), "no-cache")
        plain, raw = self.get("/generated/pilot/scene.json")
        self.assertIsNone(plain.getheader("Content-Encoding"))
        self.assertEqual(raw, self.scene)
        self.assertEqual(int(plain.getheader("Content-Length")), len(self.scene))
        self.assertNotEqual(plain.getheader("ETag"), response.getheader("ETag"))

    def test_head_matches_get(self):
        get, body = self.get("/generated/pilot/scene.json", **{"Accept-Encoding": "gzip"})
        head, empty = self.get("/generated/pilot/scene.json", "HEAD", **{"Accept-Encoding": "gzip"})
        self.assertEqual(empty, b"")
        self.assertEqual(head.getheader("Content-Length"), get.getheader("Content-Length"))
        self.assertEqual(head.getheader("ETag"), get.getheader("ETag"))

    def test_etag_revalidation_and_change(self):
        first, _ = self.get("/generated/pilot/scene.json", **{"Accept-Encoding": "gzip"})
        tag = first.getheader("ETag")
        again, body = self.get("/generated/pilot/scene.json", **{"Accept-Encoding": "gzip", "If-None-Match": tag})
        self.assertEqual(again.status, 304)
        self.assertEqual(body, b"")
        self.assertEqual(again.getheader("ETag"), tag)
        path = self.bundle / "scene.json"
        path.write_bytes(self.scene + b" ")
        stat = path.stat()
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))
        changed, body = self.get("/generated/pilot/scene.json", **{"Accept-Encoding": "gzip", "If-None-Match": tag})
        self.assertEqual(changed.status, 200)
        self.assertEqual(gzip.decompress(body), self.scene + b" ")

    def test_cache_policy_and_binary(self):
        asset, _ = self.get("/assets/index-B0HsZJd9.js", **{"Accept-Encoding": "gzip"})
        self.assertEqual(asset.getheader("Cache-Control"), IMMUTABLE)
        self.assertEqual(asset.getheader("Content-Encoding"), "gzip")
        tile, _ = self.get("/generated/pilot/streets-1-2-0123456789abcdef.json")
        self.assertEqual(tile.getheader("Cache-Control"), IMMUTABLE)
        index, _ = self.get("/", **{"Accept-Encoding": "gzip"})
        self.assertEqual(index.status, 200)
        self.assertEqual(index.getheader("Cache-Control"), "no-cache")
        self.assertEqual(index.getheader("Content-Encoding"), "gzip")
        binary, body = self.get("/generated/pilot/terrain.bin", **{"Accept-Encoding": "gzip"})
        self.assertIsNone(binary.getheader("Content-Encoding"))
        self.assertEqual(len(body), 100)
        missing, _ = self.get("/generated/pilot/nothing.json")
        self.assertEqual(missing.status, 404)
        escape, _ = self.get("/generated/../../etc/passwd")
        self.assertEqual(escape.status, 404)

    def test_baked_parents_are_sent_as_stored(self):
        # docs/PERFORMANCE.md 2.7: stored gzip-compressed and inflated by the tile worker; immutable by name.
        baked, body = self.get("/generated/pilot/hlod-l3-0--1-0123456789abcdef.bin", **{"Accept-Encoding": "gzip"})
        self.assertEqual(baked.status, 200)
        self.assertIsNone(baked.getheader("Content-Encoding"))
        self.assertEqual(body, self.baked)
        self.assertEqual(baked.getheader("Cache-Control"), IMMUTABLE)

    def test_helpers(self):
        self.assertTrue(accepts_gzip("gzip, deflate, br"))
        self.assertTrue(accepts_gzip("br;q=1.0, gzip;q=0.5"))
        self.assertFalse(accepts_gzip("gzip;q=0"))
        self.assertFalse(accepts_gzip("identity"))
        self.assertFalse(accepts_gzip(None))
        self.assertEqual(cache_policy("/generated/vilnius/scene.json"), "no-cache")
        self.assertEqual(cache_policy("/generated/vilnius/graph-9b48bf70c9e28c0c.json"), IMMUTABLE)
        self.assertEqual(cache_policy("/assets/street-worker-CMOJsezs.js"), IMMUTABLE)
        self.assertEqual(cache_policy("/index.html"), "no-cache")
        self.assertEqual(cache_policy("/generated/vilnius/inventory-summary.json"), "no-cache")


if __name__ == "__main__":
    unittest.main()
