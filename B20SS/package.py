"""Builds a release archive: the built C++ programs and the Python that runs beside them, in one zip.

    py package.py [--build DIR] [--out DIR] [--allow-dirty]

Run from B20SS after the optimised build (`bash verify.sh` makes it). The archive unpacks to a folder that runs
with Python and `pip install -r B20SS/requirements.txt` alone: no compiler, no git. What goes in is what git
tracks, without the tests, plus the programs and, on Windows, the three MinGW libraries they load. PyQt6 and the
other Python packages are not bundled. Nothing is published: whoever hands the archive on answers for the
project's licence (GPL-3.0-or-later, LICENSE and NOTICE), which asks that the source go with it.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import time
import zipfile

B20SS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(B20SS)

sys.path.insert(0, B20SS)
from fmofp_demo.demo import binaries, default_build_dir  # noqa: E402  (after the path is set)

# Tracked files that go in: the port's Python, the display classes it imports and the documents.
TREES = ("B20SS/FMOFP", "B20SS/FMOFP_User_Manual", "B20SS/icd", "B20SS/fmofp_bus", "B20SS/fmofp_cli",
         "B20SS/fmofp_demo", "B20SS/fmofp_display", "B20SS/fmofp_plant", "B20SS/fmofp_recorder",
         "B20SS/fmofp_scenario")
FILES = ("LICENSE", "NOTICE", "README.md", "B20SS/requirements.txt", "B20SS/ofp/README.md")
TEST_FOLDERS = "tests"  # a folder of this name, in any case, stays out
MINGW_LIBRARIES = ("libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll")
OLD = (2020, 1, 1, 0, 0, 0)  # the sources' date in the archive: the demo refuses programs older than a source

HOW_TO_RUN = """# Running this release

1. Python 3.10 to 3.14 (a regular build, not the free-threaded one).
2. `pip install -r B20SS/requirements.txt`
3. From the `B20SS` folder: `py -m fmofp_demo` (Windows) or `python3 -m fmofp_demo` (Linux).

On Linux unpack with `unzip`, which keeps the programs' permission to run.

`MANIFEST.txt` lists every file with its SHA-256. The tests are not in the archive: the prompt's `test` command
needs the repository.
"""


def git(*arguments):
    return subprocess.run(["git", "-C", REPO, *arguments], capture_output=True, text=True, check=True).stdout


def tracked_files():
    names = git("ls-files", "-z", "--", *TREES, *FILES).split("\0")
    return sorted(n for n in names if n and TEST_FOLDERS not in n.lower().split("/")[:-1])


def program_line(path):
    """"name release (commit hash, ICD x.y STATUS)", or None."""
    environment = dict(os.environ)
    if sys.platform == "win32":
        environment["PATH"] = mingw_bin() + os.pathsep + environment.get("PATH", "")
    try:
        result = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10, env=environment)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def mingw_bin():
    """Where the MinGW libraries are: beside the compiler on the PATH, else MSYS2's usual place."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):  # shutil.which does not find a .dll
        if folder and os.path.isfile(os.path.join(folder, MINGW_LIBRARIES[1])):
            return folder
    return r"C:\msys64\ucrt64\bin"


def checked_programs(build, allow_dirty):
    """The programs the demo runs, as {archive name: path}, after checking they are one build of this tree."""
    paths = binaries(build)
    missing = [p for p in paths.values() if not os.path.isfile(p)]
    if missing:
        sys.exit(f"package: not built: {missing[0]}")
    lines = {name: program_line(path) for name, path in paths.items()}
    silent = sorted(name for name, line in lines.items() if not line)
    if silent:
        sys.exit("package: no answer to --version: " + ", ".join(silent))
    built = {line.split(" ", 1)[1] for line in lines.values()}
    if len(built) != 1:
        sys.exit("package: the programs are from different builds; build again")
    words = built.pop()  # "0.1.0 (commit 1234abcd, ICD 1.32 DRAFT)"
    release = words.split()[0]
    commit = words.split("commit ", 1)[1].split(",", 1)[0]
    head = git("rev-parse", "HEAD").strip()
    if not allow_dirty:
        if commit.endswith("-dirty") or not head.startswith(commit.split("-g")[-1]):
            sys.exit(f"package: the programs say commit {commit}, the tree is at {head[:10]}; commit, build again "
                     f"(or --allow-dirty for a trial)")
        if git("status", "--porcelain").strip():
            sys.exit("package: the tree has uncommitted changes (or --allow-dirty for a trial)")
    folder = os.path.basename(os.path.normpath(build))
    programs = {}
    for name, path in paths.items():
        inside = "bc" if name == "bc" else "partitions"
        programs[f"B20SS/ofp/build/{folder}/{inside}/{os.path.basename(path)}"] = path
    if sys.platform == "win32":
        for inside in ("bc", "partitions"):
            for library in MINGW_LIBRARIES:
                programs[f"B20SS/ofp/build/{folder}/{inside}/{library}"] = os.path.join(mingw_bin(), library)
    return release, commit, programs


def package(build, out, allow_dirty):
    release, commit, programs = checked_programs(build, allow_dirty)
    system = "win64" if sys.platform == "win32" else "linux"
    name = f"fmofp-{release}-{commit}-{system}"
    os.makedirs(out, exist_ok=True)
    archive = os.path.join(out, name + ".zip")
    manifest = []
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
        def add(inside, data, when, mode=0o644):
            info = zipfile.ZipInfo(f"{name}/{inside}", when)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100000 | mode) << 16
            zipped.writestr(info, data)
            manifest.append(f"{hashlib.sha256(data).hexdigest()}  {inside}")

        for inside in tracked_files():
            with open(os.path.join(REPO, inside), "rb") as source:
                add(inside, source.read(), OLD)
        add("RUNNING.md", HOW_TO_RUN.encode("utf-8"), OLD)
        # Last, and dated now: unpacked in this order or with these dates, the programs are the newest files.
        now = time.localtime()[:6]
        for inside, path in sorted(programs.items()):
            with open(path, "rb") as built:
                add(inside, built.read(), now, 0o755)
        zipped.writestr(f"{name}/MANIFEST.txt", "\n".join(manifest) + "\n")
    return archive


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a release archive.")
    parser.add_argument("--build", default=None, help="the C++ build directory (default: the optimised one)")
    parser.add_argument("--out", default=os.path.join(REPO, "dist"), help="where the zip goes (default: dist/)")
    parser.add_argument("--allow-dirty", action="store_true", help="a trial archive from an uncommitted tree")
    options = parser.parse_args(argv)
    archive = package(options.build or default_build_dir(), options.out, options.allow_dirty)
    print(f"package: {archive} ({os.path.getsize(archive) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
