"""Tests for the pinned tool installer (`quality/install_tool.sh`, #717)."""

import hashlib
import io
import json
import os
import platform
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "quality" / "install_tool.sh"


class InstallTool(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.cache = self.directory / "cache"
        self.archive = self.directory / "hello.zip"
        program = zipfile.ZipInfo("hello-1/hello")
        program.external_attr = 0o755 << 16
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr(program, "#!/bin/sh\necho hello\n")
        self.pin = {
            "version": "1.0",
            "platform": f"{platform.system()}-{platform.machine()}",
            "url": self.archive.as_uri(),
            "sha256": hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            "released": "2026-01-01",
            "file": "hello-1/hello",
        }

    def install(self, name="hello"):
        pins = self.directory / "tools.json"
        pins.write_text(json.dumps({"hello": self.pin}), encoding="utf-8")
        return subprocess.run(
            ["bash", str(SCRIPT), name, str(pins)],
            env={**os.environ, "XDG_CACHE_HOME": str(self.cache)},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_refused(self, done, reason):
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn(reason, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertEqual([path for path in self.cache.rglob("*") if path.is_file()], [])

    def test_prints_the_path_of_a_program_that_runs(self):
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(subprocess.check_output([done.stdout.strip()]), b"hello\n")

    def test_downloads_a_release_only_once(self):
        first = self.install()
        self.archive.unlink()
        second = self.install()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(second.stdout, first.stdout)

    def test_refuses_a_checksum_mismatch(self):
        self.pin["sha256"] = "0" * 64
        self.assert_refused(self.install(), "checksum mismatch")

    def test_a_changed_checksum_does_not_find_the_old_copy(self):
        self.install()
        self.pin["sha256"] = "0" * 64
        done = self.install()
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("checksum mismatch", done.stderr)

    def test_refuses_a_failed_download(self):
        self.archive.unlink()
        self.assert_refused(self.install(), "could not download")

    def test_refuses_an_archive_without_the_program(self):
        self.pin["file"] = "hello-1/absent"
        self.assert_refused(self.install(), "holds no hello-1/absent")

    def test_refuses_another_platform(self):
        self.pin["platform"] = "Plan9-mips"
        self.assert_refused(self.install(), "is pinned for Plan9-mips")

    def test_installs_a_download_that_is_not_an_archive(self):
        program = self.directory / "hello-linux-x64"
        program.write_text("#!/bin/sh\necho bare\n", encoding="utf-8")
        self.pin["url"] = program.as_uri()
        self.pin["sha256"] = hashlib.sha256(program.read_bytes()).hexdigest()
        self.pin["file"] = "hello"
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(subprocess.check_output([done.stdout.strip()]), b"bare\n")

    def test_unpacks_an_npm_package(self):
        package = self.directory / "hello-1.0.tgz"
        text = b"#!/bin/sh\necho packed\n"
        program = tarfile.TarInfo("package/bin/hello")
        program.mode = 0o755
        program.size = len(text)
        with tarfile.open(package, "w:gz") as archive:
            archive.addfile(program, io.BytesIO(text))
        self.pin["url"] = package.as_uri()
        self.pin["sha256"] = hashlib.sha256(package.read_bytes()).hexdigest()
        self.pin["file"] = "package/bin/hello"
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(subprocess.check_output([done.stdout.strip()]), b"packed\n")

    def test_a_tool_for_any_platform_is_installed_here(self):
        self.pin["platform"] = "any"
        self.assertEqual(self.install().returncode, 0)

    def test_refuses_a_tool_that_is_not_pinned(self):
        self.assert_refused(self.install("absent"), "absent is not in")

    def test_refuses_a_pin_without_a_checksum(self):
        del self.pin["sha256"]
        self.assert_refused(self.install(), "hello has no sha256")


if __name__ == "__main__":
    unittest.main()
