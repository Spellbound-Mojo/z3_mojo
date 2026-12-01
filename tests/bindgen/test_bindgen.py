"""Unit tests for the z3_mojo bindgen pipeline (snapshot, diff, overrides, native staging)."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from bindgen import config, diff, package_native, snapshot


class TestBindgenPipeline(unittest.TestCase):
    def test_committed_snapshot_is_complete_and_verified(self):
        snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
        pin = config.pinned()
        self.assertEqual(snap["z3"]["version"], pin["version"])
        self.assertEqual(snap["z3"]["commit"], pin["commit"])
        self.assertGreaterEqual(len(snap["c_functions"]), 800)
        self.assertEqual(set(snap["native_libraries"]), {"linux-64", "linux-aarch64", "osx-arm64"})
        for h, info in snap["handles"].items():
            self.assertIn(info["ownership"], ("refcounted", "explicit_del", "context_managed", "borrowed"), h)
        for fn_name, fn in snap["c_functions"].items():
            st = fn["public_binding"]["status"]
            self.assertIn(st, ("auto", "manual", "lifecycle", "excluded"), fn_name)
        public_exposed = sum(
            1 for fn in snap["c_functions"].values() if fn["public_binding"]["status"] in ("auto", "manual")
        )
        self.assertGreaterEqual(public_exposed, 750)

    def test_diff_empty_on_identical_snapshots(self):
        snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
        out = diff.diff(snap, snap)
        self.assertIn("No API changes.", out)

    def test_diff_reports_added_removed_changed_and_enum_renumbering(self):
        old = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
        new = copy.deepcopy(old)
        new["z3"]["version"] = "9.9.9"
        new["c_functions"]["Z3_brand_new_fn"] = {
            "header": "z3_api.h",
            "returns": "void",
            "params": [{"type": "Z3_context", "name": "c", "is_array": False}],
            "deprecated": False,
            "def_api": None,
            "library": "libz3",
        }
        del new["c_functions"]["Z3_mk_config"]
        new["enums"]["Z3_lbool"]["values"]["TRUE"] = 99
        new["handles"]["Z3_ast"]["ownership"] = "refcounted"

        report = diff.diff(old, new)
        self.assertIn("C functions added (1)", report)
        self.assertIn("`Z3_brand_new_fn`", report)
        self.assertIn("C functions removed (1)", report)
        self.assertIn("`Z3_mk_config`", report)
        self.assertIn("Enum changes (1)", report)
        self.assertIn("TRUE 1->99", report)
        self.assertIn("Handle ownership changes (1)", report)

    def test_package_native_stage_matches_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "stage"
            manifest = package_native.stage(config.BINARY_DIR, prefix)
            self.assertEqual(manifest["platform"], config.platform_name())
            lib_name = config.library_filename("libz3")
            self.assertTrue((prefix / "lib/z3_mojo/lib" / lib_name).is_file())
            self.assertTrue((prefix / "lib/z3_mojo/native-libraries.json").is_file())
            self.assertTrue((prefix / "share/licenses/z3_mojo/LICENSE").is_file())
            self.assertTrue((prefix / "share/licenses/z3_mojo/NOTICE").is_file())
            self.assertTrue((prefix / "share/licenses/z3_mojo/z3-LICENSE.txt").is_file())


if __name__ == "__main__":
    unittest.main()
