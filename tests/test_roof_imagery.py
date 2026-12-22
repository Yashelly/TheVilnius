# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import numpy as np
from PIL import Image
from shapely.geometry import Polygon, mapping

from scripts import roof_imagery as imagery


def image_bytes(size=16, image_format="PNG"):
    stream = io.BytesIO()
    Image.new("RGBA", (size, size), (123, 80, 57, 255)).save(stream, format=image_format)
    return stream.getvalue()


class RoofImagery(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "samples"
        self.receipt = self.folder / "block.json"
        self.png = self.folder / "block.png"
        self.request = (self.folder, "block", 25.0, 54.0, 16)
        self.opener = self.enterContext(patch.object(imagery, "build_opener")).return_value

    def respond(self, data=None, **changes):
        def fake_open(request, timeout):
            url = urlsplit(request.full_url)
            self.assertEqual(url.hostname, "www.geoportal.lt")
            self.assertEqual(url.scheme, "https")
            self.assertTrue(url.path.endswith("/nzt_ort10lt_2024_2026/MapServer/export"))
            params = parse_qs(url.query)
            self.assertEqual(params["layers"], ["show:6"])
            self.assertEqual(params["format"], ["png32"])
            self.assertEqual(params["bboxSR"], ["3857"])
            self.assertEqual(params["imageSR"], ["3857"])
            self.assertEqual(params["size"], ["16,16"])
            if params["f"] == ["image"]:
                return io.BytesIO(image_bytes() if data is None else data)
            self.assertEqual(params["f"], ["json"])
            extent = dict(zip(("xmin", "ymin", "xmax", "ymax"), map(float, params["bbox"][0].split(","))))
            extent["spatialReference"] = dict(wkid=102100, latestWkid=3857)
            result = dict(width=16, height=16, extent=extent, href="https://example.org/ignore.png")
            result.update(changes)
            return io.BytesIO(json.dumps(result).encode())
        self.opener.open.side_effect = fake_open

    def test_explicit_download_then_offline_use_with_attribution(self):
        self.respond()
        meta, image = imagery.load_export(*self.request, fetch=True)
        self.assertEqual(image.shape, (16, 16, 3))
        self.assertEqual(image.dtype, np.uint8)
        np.testing.assert_array_equal(image[0, 0], [123, 80, 57])
        self.assertEqual(meta["sha256"], hashlib.sha256(self.png.read_bytes()).hexdigest())
        self.assertEqual(meta["credit"], "ORT10LT © NŽT, © VšĮ SSVA")
        self.assertEqual(meta["licence"], "https://creativecommons.org/licenses/by/4.0/")
        self.assertEqual(meta, json.loads(self.receipt.read_bytes()))
        for fetch in (False, True):
            cached, rgb = imagery.load_export(*self.request, fetch=fetch)
            self.assertEqual(cached, meta)
            np.testing.assert_array_equal(rgb, image)
        self.assertEqual(self.opener.open.call_count, 2)

    def test_no_hidden_fetch_or_repair(self):
        with self.assertRaises(FileNotFoundError):
            imagery.load_export(*self.request)
        self.assertFalse(self.folder.exists())
        self.folder.mkdir()
        self.png.write_bytes(b"existing image")
        with self.assertRaises(FileNotFoundError):
            imagery.load_export(*self.request, fetch=True)
        self.assertEqual(self.png.read_bytes(), b"existing image")
        self.assertFalse(self.receipt.exists())
        self.opener.open.assert_not_called()

    def test_damaged_and_repurposed_cache_entries_are_never_refetched(self):
        self.respond()
        meta, _ = imagery.load_export(*self.request, fetch=True)
        extent = meta["extent"]
        for changes in (dict(extent=dict(extent, xmin=extent["xmin"] + 1)),
                        dict(extent=dict(extent, spatialReference={"wkid": 4326})),
                        dict(extent=dict(extent, xmax=float("nan"))),
                        dict(verification="https://example.org/other"), dict(sha256="wrong"),
                        dict(url=meta["url"].replace("show%3A6", "show%3A3"))):
            with self.subTest(changes=changes):
                raw = json.dumps(dict(meta, **changes)).encode()
                self.receipt.write_bytes(raw)
                with self.assertRaises(ValueError):
                    imagery.load_export(*self.request, fetch=True)
                self.assertEqual(self.receipt.read_bytes(), raw)
        self.receipt.write_text(json.dumps(meta))
        with self.assertRaises(ValueError):
            imagery.load_export(self.folder, "block", 25.01, 54, 16, fetch=True)
        self.png.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            imagery.load_export(*self.request, fetch=True)
        self.assertEqual(self.opener.open.call_count, 2)

    def test_reject_bad_server_metadata_before_requesting_pixels(self):
        for i, changes in enumerate((dict(width=15), dict(extent={}), dict(extent={"spatialReference": {"wkid": 4326}}))):
            self.respond(**changes)
            with self.assertRaises(ValueError):
                imagery.load_export(*self.request, fetch=True)
            self.assertEqual(self.opener.open.call_count, i + 1)
            self.assertFalse(self.folder.exists())

    def test_reject_invalid_png_before_creating_either_file(self):
        for payload in (b"unavailable", image_bytes(12), image_bytes(16, "TIFF"), image_bytes()[:-15]):
            self.respond(data=payload)
            with self.assertRaises(ValueError):
                imagery.load_export(*self.request, fetch=True)
            self.assertFalse(self.folder.exists())

    def test_reject_invalid_arguments_before_touching_the_cache(self):
        with self.assertRaises(ValueError):
            imagery.load_export(*self.request, fetch="false")
        for key in ("../escape", "", "sub/file", "CON", "C:\\file", "a.txt", "a:b"):
            with self.assertRaises(ValueError):
                imagery.load_export(self.folder, key, 25, 54, 16, fetch=True)
        for args in ((181, 54, 16), (25, 90, 16), (25, float("nan"), 16), (25, 54, 3001),
                     (25, 54, 0), (25, 54, 16.0), (25, 54, True)):
            with self.assertRaises(ValueError):
                imagery.load_export(self.folder, "block", *args, fetch=True)
        self.opener.open.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_existing_receipt_is_not_replaced_if_its_image_is_missing(self):
        self.folder.mkdir()
        self.receipt.write_bytes(b"existing file")
        with self.assertRaises(FileNotFoundError):
            imagery.load_export(*self.request, fetch=True)
        self.assertEqual(self.receipt.read_bytes(), b"existing file")
        self.opener.open.assert_not_called()

    def test_non_polygon_and_invalid_latitudes_are_rejected(self):
        for geometry in ({"type": "Point", "coordinates": [0, 0]},
                         Polygon([(25, 88), (26, 88), (25, 89)])):
            with self.assertRaises(ValueError):
                imagery.pixel_outline(geometry, {})

    def test_projection_preserves_the_courtyard_and_points_north_up(self):
        self.respond()
        meta, _ = imagery.load_export(*self.request, fetch=True)
        def ring(step):
            return [(25 + x * step, 54 + y * step) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        footprint = Polygon(ring(1e-5), [ring(3e-6)])
        projected = imagery.pixel_outline(mapping(footprint), meta)
        self.assertEqual(projected, imagery.pixel_outline(footprint, meta))
        self.assertEqual(len(projected.interiors), 1)
        self.assertTrue(projected.is_valid)
        self.assertAlmostEqual(projected.centroid.x, 8, places=4)
        self.assertAlmostEqual(projected.centroid.y, 8, places=4)
        southwest, southeast, northeast = list(projected.exterior.coords)[:3]
        self.assertLess(southwest[0], southeast[0])
        self.assertLess(northeast[1], southeast[1])
        self.assertAlmostEqual(southeast[1] - northeast[1], 11.132, places=2)
