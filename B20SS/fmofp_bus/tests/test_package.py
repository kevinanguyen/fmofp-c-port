"""The release archive (package.py): what is in it, what is not, and that its programs run where it is unpacked."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from fmofp_bus.tests._support import binary_env

B20SS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@unittest.skipUnless(os.environ.get("FMOFP_BC"), "set FMOFP_BC to the fmofp_bc binary to run")
class PackageTest(unittest.TestCase):
    def test_the_archive_holds_the_aircraft_and_runs_unpacked(self):
        build = os.path.dirname(os.path.dirname(os.path.abspath(os.environ["FMOFP_BC"])))
        # Windows can still hold a just-run program for a moment (a virus scanner): that must not fail the test.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            made = subprocess.run([sys.executable, os.path.join(B20SS, "package.py"), "--build", build, "--out", folder,
                                   "--allow-dirty"], capture_output=True, text=True, timeout=120, env=binary_env())
            self.assertEqual(0, made.returncode, made.stdout + made.stderr)
            (archive,) = [f for f in os.listdir(folder) if f.endswith(".zip")]
            with zipfile.ZipFile(os.path.join(folder, archive)) as zipped:
                names = zipped.namelist()
                zipped.extractall(folder)
                for info in zipped.infolist():  # as unzip does and extractall does not: the permission to run
                    os.chmod(os.path.join(folder, info.filename), (info.external_attr >> 16) or 0o644)
            root = os.path.join(folder, archive[:-len(".zip")])
            inside = {n.split("/", 1)[1] for n in names}
            for wanted in ("LICENSE", "NOTICE", "RUNNING.md", "B20SS/requirements.txt", "B20SS/fmofp_demo/demo.py",
                           "B20SS/fmofp_bus/icd/messages.py", "B20SS/FMOFP/Main.py"):
                self.assertIn(wanted, inside)
            unwanted = [n for n in inside if "/tests/" in n or "/Tests/" in n or "PyQt6" in n or n.startswith("sstr/")]
            self.assertEqual([], unwanted, "no tests, no bundled packages, none of the instructors' folder")

            with open(os.path.join(root, "MANIFEST.txt"), encoding="utf-8") as manifest:
                for line in manifest.read().splitlines():
                    digest, path = line.split("  ", 1)
                    with open(os.path.join(root, path), "rb") as unpacked:
                        self.assertEqual(digest, hashlib.sha256(unpacked.read()).hexdigest(), path)

            # The unpacked demo sees every program, finds none older than a source, and each answers --version.
            check = ("from fmofp_demo import demo\n"
                     "paths = demo.binaries(demo.default_build_dir())\n"
                     "assert not demo.missing_binaries(paths), demo.missing_binaries(paths)\n"
                     "assert demo.source_newer_than_binaries(paths) is None, demo.source_newer_than_binaries(paths)\n"
                     "for line in demo.version_report(paths): print(line)\n")
            run = subprocess.run([sys.executable, "-c", check], cwd=os.path.join(root, "B20SS"), capture_output=True,
                                 text=True, timeout=120, env=binary_env())
            self.assertEqual(0, run.returncode, run.stdout + run.stderr)
            self.assertIn("flight software: fmofp_bc", run.stdout)
            self.assertNotIn("note:", run.stdout)


if __name__ == "__main__":
    unittest.main()
