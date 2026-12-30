"""Tests for the vendored library list and its SBOM (#735)."""

import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import vendored_libraries as vendored  # noqa: E402

CODE = b"export const x = 1;\n"


def entry(**changes):
    """A manifest entry that matches `CODE`, with `changes` applied."""
    fields = {
        "file": "x.js",
        "name": "x",
        "version": "1.2.3",
        "source": "https://registry.npmjs.org/x/-/x-1.2.3.tgz",
        "sourcePath": "package/x.js",
        "licence": "MIT",
        "releaseDate": "2024-02-07",
        "sha256": hashlib.sha256(CODE).hexdigest(),
    }
    fields.update(changes)
    return {key: value for key, value in fields.items() if value is not None}


class VendorFolder(unittest.TestCase):
    """A temporary vendor folder holding one listed library."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.add_file("x.js")
        self.write_manifest([entry()])

    def add_file(self, name, content=CODE):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def write_manifest(self, libraries):
        text = json.dumps({"libraries": libraries})
        (self.folder / "manifest.json").write_text(text, encoding="utf-8")

    def run_main(self, *arguments):
        """The script's exit code, standard output and standard error."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = vendored.main([*arguments, "--vendor-dir", str(self.folder)])
        return code, out.getvalue(), err.getvalue()

    def assert_refused(self, *expected):
        code, _, err = self.run_main("check")
        self.assertEqual(code, 1, err)
        for text in expected:
            self.assertIn(text, err)


class Check(VendorFolder):
    def test_accepts_a_folder_that_matches_its_manifest(self):
        code, out, err = self.run_main("check")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("1 vendored library", out)

    def test_refuses_a_file_missing_from_the_manifest(self):
        self.add_file("deep/y.js")
        self.assert_refused("deep/y.js: not listed")

    def test_refuses_a_listed_file_that_is_absent(self):
        (self.folder / "x.js").unlink()
        self.assert_refused("x.js: listed in the manifest but absent")

    def test_refuses_a_file_whose_checksum_differs(self):
        changed = CODE + b"// edited\n"
        self.add_file("x.js", changed)
        self.assert_refused("x.js: SHA-256", hashlib.sha256(changed).hexdigest())

    def test_reports_every_problem_at_once(self):
        self.add_file("y.js")
        self.add_file("x.js", b"")
        self.assert_refused("y.js: not listed", "x.js: SHA-256")

    def test_refuses_the_same_file_listed_twice(self):
        self.write_manifest([entry(), entry()])
        self.assert_refused("x.js: listed 2 times")

    def test_refuses_an_entry_with_a_missing_or_blank_field(self):
        for field in entry():
            for value in (None, "", 7):
                with self.subTest(field=field, value=value):
                    self.write_manifest([entry(**{field: value})])
                    self.assert_refused(f'"{field}"')

    def test_refuses_a_field_it_does_not_know(self):
        self.write_manifest([entry(license="MIT")])
        self.assert_refused('unknown field "license"')

    def test_refuses_a_source_that_is_not_that_release(self):
        # Catches a version raised without its source, or the reverse.
        for source in (
            "https://registry.npmjs.org/x/-/x-1.2.2.tgz",
            "https://example.com/x/-/x-1.2.3.tgz",
        ):
            with self.subTest(source=source):
                self.write_manifest([entry(source=source)])
                self.assert_refused("https://registry.npmjs.org/x/-/x-1.2.3.tgz")

    def test_accepts_the_source_of_a_scoped_package(self):
        source = "https://registry.npmjs.org/@scope/x/-/x-1.2.3.tgz"
        self.write_manifest([entry(name="@scope/x", source=source)])
        self.assertEqual(self.run_main("check")[0], 0)

    def test_refuses_a_release_date_that_is_not_a_date(self):
        for date in ("2024-02-30", "7 Feb 2024", "20240207"):
            with self.subTest(date=date):
                self.write_manifest([entry(releaseDate=date)])
                self.assert_refused(date)

    def test_refuses_a_manifest_it_cannot_read(self):
        manifest = self.folder / "manifest.json"
        for text in ("{", "[]", "{}", '{"libraries": {}}', '{"libraries": ["x"]}'):
            with self.subTest(text=text):
                manifest.write_text(text, encoding="utf-8")
                self.assert_refused("manifest.json")
        manifest.unlink()
        self.assert_refused("manifest.json")


class Sbom(VendorFolder):
    def sbom(self):
        """The SBOM that the script writes for the folder."""
        target = self.folder.parent / f"{self.folder.name}.cdx.json"
        self.addCleanup(target.unlink, missing_ok=True)
        code, _, err = self.run_main("sbom", str(target))
        self.assertEqual(code, 0, err)
        return json.loads(target.read_text(encoding="utf-8"))

    def test_has_the_cyclonedx_1_5_shape(self):
        sbom = self.sbom()
        self.assertEqual(sbom["bomFormat"], "CycloneDX")
        self.assertEqual(sbom["specVersion"], "1.5")
        self.assertEqual(sbom["version"], 1)
        version = json.loads((ROOT / "version.json").read_text())["version"]
        self.assertEqual(
            sbom["metadata"]["component"],
            {
                "type": "application",
                "bom-ref": f"neat-ai-explore@{version}",
                "name": "neat-ai-explore",
                "version": version,
            },
        )

    def test_carries_a_timestamp_and_its_own_serial_number(self):
        first, second = self.sbom(), self.sbom()
        self.assertRegex(
            first["metadata"]["timestamp"],
            r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$",
        )
        self.assertRegex(
            first["serialNumber"],
            r"^urn:uuid:[0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}$",
        )
        self.assertNotEqual(first["serialNumber"], second["serialNumber"])

    def test_lists_a_library_with_its_purl_and_checksum(self):
        self.assertEqual(
            self.sbom()["components"],
            [
                {
                    "type": "library",
                    "bom-ref": "pkg:npm/x@1.2.3#x.js",
                    "name": "x",
                    "version": "1.2.3",
                    "hashes": [{"alg": "SHA-256", "content": entry()["sha256"]}],
                    "licenses": [{"license": {"id": "MIT"}}],
                    "purl": "pkg:npm/x@1.2.3",
                    "externalReferences": [
                        {"type": "distribution", "url": entry()["source"]}
                    ],
                }
            ],
        )

    def test_encodes_the_scope_of_a_scoped_package(self):
        source = "https://registry.npmjs.org/@scope/x/-/x-1.2.3.tgz"
        self.write_manifest([entry(name="@scope/x", source=source)])
        purl = self.sbom()["components"][0]["purl"]
        self.assertEqual(purl, "pkg:npm/%40scope/x@1.2.3")

    def test_is_empty_when_nothing_is_vendored(self):
        (self.folder / "x.js").unlink()
        self.write_manifest([])
        self.assertEqual(self.sbom()["components"], [])

    def test_is_not_written_when_the_check_fails(self):
        self.add_file("y.js")
        target = self.folder.parent / f"{self.folder.name}.cdx.json"
        code, _, err = self.run_main("sbom", str(target))
        self.assertEqual(code, 1)
        self.assertIn("y.js: not listed", err)
        self.assertFalse(target.exists())


class Repository(unittest.TestCase):
    """The real `docs/vendor/`, and the places that run the script."""

    def test_the_vendored_libraries_match_their_manifest(self):
        libraries, problems = vendored.read_libraries(vendored.VENDOR_DIR)
        self.assertEqual(problems, [])
        purls = [vendored.component(library)["purl"] for library in libraries]
        self.assertRegex(" ".join(purls), r"pkg:npm/fflate@\d+\.\d+\.\d+")

    def test_the_quality_gate_and_quality_sh_run_the_check(self):
        for path in (".github/workflows/deno-quality.yml", "quality.sh"):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                self.assertRegex(text, r"(?m)scripts/vendored_libraries\.py\"? check$")

    def test_deploy_writes_the_sbom_before_publishing_and_without_deno(self):
        path = ROOT / ".github/workflows/deploy.yml"
        text = path.read_text(encoding="utf-8")
        code = re.sub(r"(?m)^\s*#.*$", "", text)
        self.assertNotIn("deno", code.lower())
        sbom = code.index("python3 scripts/vendored_libraries.py sbom sbom.cdx.json")
        self.assertLess(sbom, code.index("actions/upload-artifact@"))
        self.assertLess(sbom, code.index("actions/upload-pages-artifact@"))
        self.assertIn('- "scripts/vendored_libraries.py"', code)


if __name__ == "__main__":
    unittest.main()
