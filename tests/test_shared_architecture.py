"""Regression checks for cross-window recipe selection and the Vilnius city pass."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.architecture import architecture_catalogs
from harness.context import ROOT, area
from harness.city_massing import generic_specs


class SharedArchitectureTests(unittest.TestCase):
    def test_import_only_the_selected_host_and_keep_the_primary(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory/"main.json").write_text('[{"target":"museum"}]')
            (directory/"shared.json").write_text('[{"target":"hall"},{"target":"wing","areas":["centre"]}]')
            config = dict(id="centre", architecture_file="main.json", architecture_imports={"shared.json":["wing"]})
            def keys():
                return [r["target"] for _, rows in architecture_catalogs(config, directory.joinpath) for r in rows]
            self.assertEqual(keys(), ["museum","wing"])
            config["id"]="elsewhere"
            with self.assertRaisesRegex(ValueError, "Missing or ambiguous"):
                keys()
            for bad in (["absent"], ["hall", "hall"], [], "hall"):
                config["architecture_imports"]["shared.json"]=bad
                with self.assertRaises(ValueError):
                    keys()

    def test_generic_massing_reads_imported_catalogs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = type("Context", (), {"reference": staticmethod(root.joinpath)})()
            (root/"north.json").write_text('{"id":"north","architecture_imports":{"shared.json":["tower"]}}')
            (root/"shared.json").write_text('[{"target":"tower","recipe":"tiered_tower"},{"target":"other"}]')
            entries, receipts = generic_specs(context, ["north"])
            self.assertEqual(list(entries), [("north","tower")])
            self.assertEqual(receipts["north/shared.json"]["file"], "shared.json")

    def test_every_previously_missing_host_has_one_owner_and_the_original_recipe(self):
        directory = ROOT / "configs"
        scan = ROOT / "docs/evidence/codex-valley-city-2026-12-13/missing.json"
        expected = json.loads(scan.read_bytes())["missing"]
        self.assertEqual(len(expected), 16)
        for row in expected:
            host, source = row["target"], row["candidates"][0][0]
            owner = area(row["owner"])
            matches = [s for _, entries in architecture_catalogs(owner, directory.joinpath)
                       for s in entries if s["target"] == host]
            original = area(source)
            catalog = json.loads((directory / original["architecture_file"]).read_bytes())
            self.assertEqual(matches, [s for s in catalog if s["target"] == host])
            self.assertEqual(len(matches), 1)
            if host in original.get("building_overrides", {}):
                self.assertEqual(owner["building_overrides"][host], original["building_overrides"][host])
