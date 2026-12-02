"""Unit tests for the z3_mojo bindgen pipeline (snapshot, diff, overrides, native staging)."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from bindgen import c_headers, config, diff, package_native, snapshot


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


class TestDoxygenAndHeaders(unittest.TestCase):
    FORBIDDEN_DOXYGEN_TOKENS = (
        "\\brief",
        "\\pre",
        "\\post",
        "\\sa",
        "\\ccode",
        "\\code",
        "\\endcode",
        "\\verbatim",
        "\\endverbatim",
        "\\remark",
        "\\warning",
        "\\param",
        "\\ref",
        "\\returns",
        "def_API(",
        "extra_API(",
    )

    def _iter_strings(self, obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, list):
            for item in obj:
                yield from self._iter_strings(item)
        elif isinstance(obj, dict):
            for val in obj.values():
                yield from self._iter_strings(val)

    def test_strip_comments_preserves_line_alignment(self):
        sample = (
            "/* block\r\n"
            "   comment */\r\n"
            "\r\n"
            "  #ifdef __cplusplus\r\n"
            "  #define FOO 1\r\n"
            "  #endif\r\n"
            "// line comment\r\n"
            "void Z3_API Z3_foo(void);\r\n"
        )
        raw_lines = sample.replace("\r\n", "\n").split("\n")
        stripped = c_headers._strip_comments(sample)
        self.assertEqual(len(raw_lines), len(stripped.split("\n")))
        self.assertEqual(stripped.split("\n")[7], "void Z3_API Z3_foo(void);")

    def test_parse_doxygen_multi_tag_formatting(self):
        raw = (
            "\\brief Create an AST node representing \\ccode{a[n-1]*x^{n-1} + ... + a[0]}.\n"
            "\n"
            "Call \\ccode{Z3_set_param_value(cfg\\, \"proof\"\\, \"true\")} with\n"
            "<module-name>.<parameter-name> and escape \\\\u{0} or existing `inline`.\n"
            "Result is \\c\n"
            "Z3_L_TRUE when valid (see #Z3_mk_bound and \\ref Z3_mk_app and \\p arg0).\n"
            "\n"
            "\\code\n"
            "    // #Z3_not_mutated <raw-angle>\n"
            "    Z3_ast x = Z3_mk_const(c, s, ty);\n"
            "\\endcode\n"
            "\n"
            "\\verbatim\n"
            "    abs(x) = #raw <keep>\n"
            "\\endverbatim\n"
            "\n"
            "- first bullet\n"
            "- second bullet\n"
            "\n"
            "\\param c logical context\n"
            "\\param t target \\c Z3_ast's value\n"
            "\\returns the new \\c Z3_ast handle\n"
            "\\pre \\c t must be non-null\n"
            "\\post Z3_algebraic_is_value(c, result)\n"
            "\\remark Thread-unsafe across contexts.\n"
            "\\note Kept as a remark entry.\n"
            "\\warning Buffer is statically allocated.\n"
            "\\sa Z3_mk_bvsub\n"
            "\\sa Z3_mk_bvadd or Z3_mk_bvsub\n"
            "\\see Z3_mk_bvmul\n"
            "\n"
            "def_API('Z3_example', AST,\n"
            "        (_in(CONTEXT), _in(AST)))\n"
            "extra_API('Z3_example_extra', VOID, ())\n"
        )
        parsed = c_headers.parse_doxygen(raw)

        self.assertEqual(
            parsed["summary"],
            "Create an AST node representing `a[n-1]*x^{n-1} + ... + a[0]`.",
        )
        self.assertIn('`Z3_set_param_value(cfg, "proof", "true")`', parsed["details"])
        self.assertIn("`<module-name>.<parameter-name>`", parsed["details"])
        self.assertIn("`\\u{0}`", parsed["details"])
        self.assertIn("`inline`", parsed["details"])
        self.assertNotIn("``inline``", parsed["details"])
        self.assertIn("Result is `Z3_L_TRUE` when valid", parsed["details"])
        self.assertIn("see `Z3_mk_bound` and `Z3_mk_app` and `arg0`", parsed["details"])
        # Code and verbatim blocks are fenced and unmutated inside.
        self.assertIn("```c\n// #Z3_not_mutated <raw-angle>\nZ3_ast x = Z3_mk_const(c, s, ty);\n```", parsed["details"])
        self.assertIn("```text\nabs(x) = #raw <keep>\n```", parsed["details"])
        self.assertIn("- first bullet\n- second bullet", parsed["details"])

        self.assertEqual(
            parsed["params"],
            [
                {"name": "c", "desc": "logical context"},
                {"name": "t", "desc": "target `Z3_ast`'s value"},
            ],
        )
        self.assertEqual(parsed["returns"], "the new `Z3_ast` handle")
        self.assertEqual(parsed["pre"], ["`t` must be non-null"])
        self.assertEqual(parsed["post"], ["Z3_algebraic_is_value(c, result)"])
        self.assertEqual(
            parsed["remarks"],
            ["Thread-unsafe across contexts.", "Kept as a remark entry."],
        )
        self.assertEqual(parsed["warnings"], ["Buffer is statically allocated."])
        self.assertEqual(parsed["see_also"], ["Z3_mk_bvsub", "Z3_mk_bvadd", "Z3_mk_bvmul"])

        for text in self._iter_strings(parsed):
            for tok in self.FORBIDDEN_DOXYGEN_TOKENS:
                self.assertNotIn(tok, text)

    def test_parse_doxygen_empty_and_def_api_only_omits_empty_fields(self):
        self.assertEqual(c_headers.parse_doxygen(""), {})
        self.assertEqual(
            c_headers.parse_doxygen("def_API('Z3_is_app', BOOL, (_in(CONTEXT), _in(AST)))"),
            {},
        )

    def test_parsed_headers_have_groups_summaries_and_no_leaked_doxygen(self):
        records = c_headers.parse()
        self.assertEqual(len(records), 817)

        non_empty_groups = [r for r in records if r.get("group") and r["group"] != "General"]
        self.assertEqual(len(non_empty_groups), len(records))

        with_summary = [r for r in records if r["parsed_doc"].get("summary")]
        # 809 of 817 functions have upstream prose; 7 have def_API-only comments and
        # Z3_fixedpoint_add_constraint has no doc comment in Z3 upstream.
        self.assertGreaterEqual(len(with_summary), 809)

        leaks = []
        for r in records:
            for text in self._iter_strings(r["parsed_doc"]):
                for tok in self.FORBIDDEN_DOXYGEN_TOKENS:
                    if tok in text:
                        leaks.append((r["name"], tok, text[:120]))
        self.assertEqual(leaks, [], f"Leaked Doxygen tokens: {leaks[:5]}")

    def test_enum_docs_cover_all_z3_enums_cleanly(self):
        docs = c_headers.enum_docs()
        self.assertGreaterEqual(len(docs), 10)
        for ename, summary in docs.items():
            self.assertTrue(summary.strip(), ename)
            for tok in self.FORBIDDEN_DOXYGEN_TOKENS:
                self.assertNotIn(tok, summary, f"Leaked {tok} in enum {ename}")


if __name__ == "__main__":
    unittest.main()
