"""The together-check and the merge check for the SSTR training tickets (root CLAUDE.md, section 9.6).

An SSTR is a training ticket: a bug planted in the C++ (`sstr/<name>/bug`, the clean code of its day plus one
commit) and its reference fix (`sstr/<name>/fix`, one commit on the bug whose tree equals the commit the bug was
cut from). Every ticket must stand alone (rule 2 of section 9.2) and the interns' fixes must merge into one
shared branch in any order and give back the clean code (rule 10). This script checks both, for any number of
tickets, from the bug and fix patches applied to today's clean code.

Commands (run from anywhere inside the repository; `py` on Windows, `python3` elsewhere):

    py sstr/together_check.py list
        The tickets found, their branches and commits.
    py sstr/together_check.py merge
        Text only, no build: every fix touches only hand-written C++; every bug applies alone and all together on
        the clean code; the fixes, applied as patches and merged as commits, in every order (or --orders N
        shuffled orders past five tickets), each apply exactly and give back the clean tree.
    py sstr/together_check.py check --new nav-ring
        The merge check, then four builds and flights: clean (every probe out), all bugs (all in), all but the
        new one (it out, the rest in), only the new one (it in, the rest out).
    py sstr/together_check.py matrix --alone --markdown
        The merge check, then clean, all bugs, all but each ticket, and with --alone only each ticket; a table
        to paste into the ledger.
    py sstr/together_check.py state --fixed nav-ring --keep
        Builds and flies one combination (--bugs a,b or --fixed a,b) and prints the probes without judging them.

Each ticket has `sstr/<name>/probe.json`:

    {"name": "nav-ring", "title": "...", "bug": "sstr/nav-ring/bug", "fix": "sstr/nav-ring/fix",
     "probe": {"source": "cli", "command": "msg MSN_STATUS",
               "in":  {"has": ["^\\s*nav_range = 0$"], "lacks": []},
               "out": {"has": ["^\\s*nav_range = (10|20|40|80|160)$"], "lacks": []}}}

`source` "cli" reads the output of `py -m fmofp_cli -c "<command>"` against the flying aircraft; "demo" reads
the demo's whole console output. The patterns are Python regular expressions searched line by line (MULTILINE),
on text whose line endings are made "\\n". A side matches when every `has` is found and no `lacks` is. The probe
reads "in" when only the `in` side matches, "out" when only the `out` side does, "unclear" otherwise.

What it never does: push, fetch, create or move a branch, or change the main working tree or its index. Patches
are applied in a temporary index (GIT_INDEX_FILE); the states it builds are commits made with `git commit-tree`
that no branch points at, checked out in one scratch worktree under --work, which is removed at the end (the
flight logs are kept when something failed), unless --keep.

Exit status: 0 OK, 1 a check failed, 2 a usage or environment error.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

IS_WINDOWS = os.name == "nt"
MSYS_BASH = r"C:\msys64\usr\bin\bash.exe"
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "together-check", "GIT_AUTHOR_EMAIL": "together-check@localhost",
    "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_NAME": "together-check",
    "GIT_COMMITTER_EMAIL": "together-check@localhost", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
}
DEMO_PORTS = 34          # the demo binds port_base + 1 .. port_base + 34
DASHBOARD_5S = re.compile(r"^t=\s*5s", re.MULTILINE)
ANSWERING = re.compile(r"(\d+)/(\d+) answering")


class UsageError(Exception):
    """Something about the command line, the repository or the machine: exit 2."""


class CheckFailed(Exception):
    """A check that cannot go on: exit 1."""


# ----------------------------------------------------------------------------------------------- git helpers

class Git:
    """git in the repository, with an optional temporary index."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.index_dir = Path(tempfile.mkdtemp(prefix="together-check-index-"))
        self.env = dict(os.environ, **GIT_IDENTITY, GIT_INDEX_FILE=str(self.index_dir / "index"))

    def run(self, *args: str, data: bytes | None = None, check: bool = True, index: bool = False,
            cwd: Path | None = None) -> subprocess.CompletedProcess:
        env = self.env if index else dict(os.environ, **GIT_IDENTITY)
        proc = subprocess.run(["git", *args], cwd=cwd or self.root, input=data, capture_output=True, env=env)
        if check and proc.returncode != 0:
            raise CheckFailed(f"git {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
        return proc

    def out(self, *args: str, **kw) -> str:
        return self.run(*args, **kw).stdout.decode(errors="replace").strip()

    def commit_of(self, ref: str) -> str | None:
        proc = self.run("rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False)
        return proc.stdout.decode().strip() or None

    def tree_of(self, ref: str) -> str:
        return self.out("rev-parse", ref + "^{tree}")

    def diff(self, a: str, b: str) -> bytes:
        return self.run("diff", "--binary", "--full-index", a, b).stdout

    def read_tree(self, tree: str) -> None:
        self.run("read-tree", tree, index=True)

    def apply(self, patch: bytes) -> str | None:
        """Applies a patch to the temporary index exactly; returns git's complaint, or None when it applied."""
        if not patch.strip():
            return None
        proc = self.run("apply", "--cached", "-", data=patch, check=False, index=True)
        return None if proc.returncode == 0 else proc.stderr.decode(errors="replace").strip()

    def write_tree(self) -> str:
        return self.out("write-tree", index=True)

    def commit_tree(self, tree: str, *parents: str, message: str = "together-check") -> str:
        args = ["commit-tree", tree, "-m", message]
        for p in parents:
            args += ["-p", p]
        return self.out(*args)

    def close(self) -> None:
        shutil.rmtree(self.index_dir, ignore_errors=True)


# ------------------------------------------------------------------------------------------------- tickets

@dataclass
class Ticket:
    name: str
    title: str
    bug_ref: str
    fix_ref: str
    probe: dict
    folder: Path
    bug: str = ""            # resolved commits
    fix: str = ""
    base: str = ""           # the bug's parent: the clean code it was cut from
    bug_from: str = ""       # "local" or "origin"
    fix_from: str = ""
    bug_patch: bytes = b""
    fix_patch: bytes = b""
    fix_files: list[str] = field(default_factory=list)


def load_tickets(sstr_dir: Path) -> list[Ticket]:
    tickets = []
    for path in sorted(sstr_dir.glob("*/probe.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            probe = data["probe"]
            if probe.get("source") not in ("cli", "demo"):
                raise ValueError("probe.source must be 'cli' or 'demo'")
            if probe["source"] == "cli" and not probe.get("command"):
                raise ValueError("a cli probe needs a command")
            for side in ("in", "out"):
                for key in ("has", "lacks"):
                    for pattern in probe[side].get(key, []):
                        re.compile(pattern)
            tickets.append(Ticket(data["name"], data.get("title", ""), data["bug"], data["fix"], probe, path.parent))
        except (KeyError, ValueError, re.error, json.JSONDecodeError) as exc:
            raise UsageError(f"{path}: {exc}") from exc
    names = [t.name for t in tickets]
    if len(set(names)) != len(names):
        raise UsageError(f"two probe.json files share a name: {names}")
    if not tickets:
        raise UsageError(f"no sstr/*/probe.json under {sstr_dir}")
    return sorted(tickets, key=lambda t: t.name)


def resolve(git: Git, name: str, prefer: str | None) -> tuple[str, str]:
    local = git.commit_of(f"refs/heads/{name}")
    origin = git.commit_of(f"refs/remotes/origin/{name}")
    if local and origin and local != origin:
        if prefer == "local":
            return local, "local"
        if prefer == "origin":
            return origin, "origin"
        raise UsageError(f"{name}: the local branch ({local[:7]}) and origin/{name} ({origin[:7]}) differ; "
                         "give --prefer local or --prefer origin")
    if local:
        return local, "local"
    if origin:
        return origin, "origin"
    raise UsageError(f"{name}: no local branch and no origin/{name}")


def prepare(git: Git, tickets: list[Ticket], prefer: str | None) -> None:
    """Resolves each ticket's commits, checks their shape and makes the two patches."""
    for t in tickets:
        t.bug, t.bug_from = resolve(git, t.bug_ref, prefer)
        t.fix, t.fix_from = resolve(git, t.fix_ref, prefer)
        parents = git.out("rev-list", "--parents", "-n", "1", t.bug).split()[1:]
        if len(parents) != 1:
            raise CheckFailed(f"{t.name}: the bug commit {t.bug[:7]} has {len(parents)} parents, not one")
        t.base = parents[0]
        fix_parents = git.out("rev-list", "--parents", "-n", "1", t.fix).split()[1:]
        if fix_parents != [t.bug]:
            raise CheckFailed(f"{t.name}: the fix commit {t.fix[:7]}'s parent is not the bug commit {t.bug[:7]}")
        if git.tree_of(t.fix) != git.tree_of(t.base):
            raise CheckFailed(f"{t.name}: the fix commit's tree differs from the tree the bug was cut from "
                              f"({t.base[:7]}): the fix does not undo exactly the bug")
        t.bug_patch = git.diff(t.base, t.bug)
        t.fix_patch = git.diff(t.bug, t.fix)
        t.fix_files = git.out("diff", "--name-only", t.bug, t.fix).splitlines()


def pick(tickets: list[Ticket], names: str) -> list[Ticket]:
    wanted = [n.strip() for n in names.split(",") if n.strip()]
    known = {t.name for t in tickets}
    unknown = [n for n in wanted if n not in known]
    if unknown:
        raise UsageError(f"unknown ticket(s): {', '.join(unknown)} (known: {', '.join(sorted(known))})")
    return [t for t in tickets if t.name in wanted]


def tree_with_bugs(git: Git, clean_tree: str, bugs: list[Ticket]) -> str:
    git.read_tree(clean_tree)
    applied: list[str] = []
    for t in bugs:
        error = git.apply(t.bug_patch)
        if error:
            after = f" after {', '.join(applied)}" if applied else " on the clean code"
            raise CheckFailed(f"the bug of {t.name} does not apply{after}: {error}")
        applied.append(t.name)
    return git.write_tree()


# -------------------------------------------------------------------------------------------- merge check

def is_hand_written_cpp(path: str) -> bool:
    if not path.startswith("B20SS/ofp/") or not path.endswith((".cpp", ".hpp", ".h")):
        return False
    return not path.startswith(("B20SS/ofp/icd/", "B20SS/ofp/build/", "B20SS/ofp/tests/"))


def changed_ranges(git: Git, clean_tree: str, bug_tree: str) -> dict[str, list[tuple[int, int]]]:
    """Line ranges, in the clean code's numbering, that a bug changes, per file."""
    text = git.out("diff", "-U0", clean_tree, bug_tree)
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = ""
    for line in text.splitlines():
        if line.startswith("--- "):
            continue
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        m = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
        if m and current:
            start, count = int(m.group(1)), int(m.group(2) or "1")
            ranges.setdefault(current, []).append((start, start + max(count, 1) - 1))
    return ranges


def orders_for(names: list[str], count: int, seed: int) -> list[list[str]]:
    if len(names) <= 5:
        return [list(p) for p in itertools.permutations(names)]
    orders = [names[i:] + names[:i] for i in range(len(names))]
    rng = random.Random(seed)
    while len(orders) < count + len(names):
        order = names[:]
        rng.shuffle(order)
        orders.append(order)
    return orders


def merge_check(git: Git, tickets: list[Ticket], clean: str, args: argparse.Namespace) -> list[str]:
    """The text-only checks of section 9.6; returns the failures (an empty list is OK)."""
    failures: list[str] = []
    clean_tree = git.tree_of(clean)
    print("Files each fix touches (rule 10: hand-written C++ under B20SS/ofp/ only):")
    for t in tickets:
        print(f"  {t.name}: {', '.join(t.fix_files) or '(nothing)'}")
        bad = [f for f in t.fix_files if not is_hand_written_cpp(f)]
        if bad:
            failures.append(f"{t.name}: its fix touches what is not hand-written C++: {', '.join(bad)}")

    print("Each bug alone on the clean code:")
    ranges: dict[str, dict[str, list[tuple[int, int]]]] = {}
    for t in tickets:
        try:
            tree = tree_with_bugs(git, clean_tree, [t])
            ranges[t.name] = changed_ranges(git, clean_tree, tree)
            print(f"  {t.name}: applies")
        except CheckFailed as exc:
            failures.append(str(exc))
            print(f"  {t.name}: DOES NOT APPLY")
    if failures:
        return failures

    shared = []
    for a, b in itertools.combinations(tickets, 2):
        for path in sorted(set(ranges[a.name]) & set(ranges[b.name])):
            gap = min(max(rb[0] - ra[1], ra[0] - rb[1]) - 1
                      for ra in ranges[a.name][path] for rb in ranges[b.name][path])
            between = "they change the same lines" if gap < 0 else f"{gap} unchanged lines between them"
            shared.append(f"  {a.name} and {b.name} share {path}: {between}")
    print("Tickets whose bugs touch the same file (information):")
    print("\n".join(shared) if shared else "  none")

    print("All bugs together on the clean code (in name order):")
    try:
        all_tree = tree_with_bugs(git, clean_tree, tickets)
        print("  applies")
    except CheckFailed as exc:
        failures.append(str(exc) + " (two bugs collide)")
        print("  DOES NOT APPLY")
        return failures

    names = [t.name for t in tickets]
    by_name = {t.name: t for t in tickets}
    orders = orders_for(names, args.orders, args.seed)
    kind = "every order" if len(names) <= 5 else f"{len(orders)} orders (seed {args.seed})"
    print(f"The fixes as patches on the all-bugs tree, {kind}:")
    bad_orders = 0
    for order in orders:
        git.read_tree(all_tree)
        for name in order:
            error = git.apply(by_name[name].fix_patch)
            if error:
                failures.append(f"order {' > '.join(order)}: the fix of {name} does not apply exactly: {error}")
                bad_orders += 1
                break
        else:
            if git.write_tree() != clean_tree:
                failures.append(f"order {' > '.join(order)}: every fix applied, but the tree is not the clean tree")
                bad_orders += 1
    print(f"  {len(orders) - bad_orders} of {len(orders)} orders apply exactly and give the clean tree")

    version = re.search(r"(\d+)\.(\d+)", git.out("--version"))
    if not version or (int(version.group(1)), int(version.group(2))) < (2, 38):
        print("The fixes as merges: SKIPPED (this git has no merge-tree --write-tree; git 2.38 or newer has)")
        return failures
    print(f"The fixes as merges (git merge-tree), {kind}:")
    all_commit = git.commit_tree(all_tree, clean, message="together-check: every bug")
    fix_commits = {}
    for t in tickets:
        git.read_tree(all_tree)
        if git.apply(t.fix_patch):
            failures.append(f"{t.name}: its fix does not apply on the all-bugs tree")
            return failures
        fix_commits[t.name] = git.commit_tree(git.write_tree(), all_commit, message=f"together-check: fix {t.name}")
    bad_merges = 0
    for order in orders:
        head = fix_commits[order[0]]
        ok = True
        for name in order[1:]:
            proc = git.run("merge-tree", "--write-tree", "--no-messages", head, fix_commits[name], check=False)
            if proc.returncode != 0:
                failures.append(f"order {' > '.join(order)}: merging the fix of {name} conflicts")
                ok = False
                break
            tree = proc.stdout.decode().split()[0]
            head = git.commit_tree(tree, head, fix_commits[name], message=f"together-check: merge {name}")
        if ok and git.tree_of(head) != clean_tree:
            failures.append(f"order {' > '.join(order)}: every merge succeeded, but the tree is not the clean tree")
            ok = False
        bad_merges += 0 if ok else 1
    print(f"  {len(orders) - bad_merges} of {len(orders)} orders merge without a conflict and give the clean tree")
    return failures


# ---------------------------------------------------------------------------------------- building, flying

def posix_path(path: Path) -> str:
    """C:\\a b\\c -> /c/a b/c for the MSYS2 shell."""
    text = str(path.resolve()).replace("\\", "/")
    if re.match(r"^[A-Za-z]:", text):
        text = "/" + text[0].lower() + text[2:]
    return text


def default_preset() -> str:
    if sys.platform == "darwin":
        return "macos-clang-release"
    return "windows-ucrt64-release" if IS_WINDOWS else "linux-gcc-release"


def build(ofp: Path, preset: str, log: Path) -> bool:
    configure = "" if (ofp / "build" / preset).is_dir() else f"cmake --preset {preset} && "
    if IS_WINDOWS and os.environ.get("MSYSTEM") != "UCRT64":
        script = f"cd '{posix_path(ofp)}' && {configure}cmake --build --preset {preset}"
        cmd = [MSYS_BASH, "-lc", script]
        env = dict(os.environ, MSYSTEM="UCRT64", CHERE_INVOKING="1")
    else:
        cmd = ["bash", "-c", f"cd '{ofp}' && {configure}cmake --build --preset {preset}"]
        env = dict(os.environ)
    with open(log, "wb") as out:
        proc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, env=env)
    if proc.returncode != 0:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"    build failed (exit {proc.returncode}); the last lines of {log}:")
        for line in lines[-30:]:
            print("      " + line)
    return proc.returncode == 0


def has_requirements(cmd: list[str]) -> bool:
    try:
        proc = subprocess.run(cmd + ["-c", "import PyQt6.QtCore, numpy, scipy"], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def pick_python(override: str | None) -> list[str]:
    if override:
        return override.split()
    candidates = [[sys.executable]]
    if shutil.which("py"):
        candidates += [["py"]] + [["py", f"-3.{minor}"] for minor in range(14, 9, -1)]
    candidates.append(["python3"])
    for cmd in candidates:
        if has_requirements(cmd):
            return cmd
    raise UsageError("no Python here can import PyQt6, numpy and scipy; give --python")


def ports_free(base: int) -> bool:
    sockets = []
    try:
        for port in range(base + 1, base + DEMO_PORTS + 1):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sockets.append(s)
            s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        for s in sockets:
            s.close()


def free_port_base(start: int) -> int:
    for base in range(start, 65000 - DEMO_PORTS, 100):
        if ports_free(base):
            return base
    raise UsageError(f"no free port base from {start} upwards")


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if IS_WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def popen(cmd: list[str], cwd: Path, out_path: Path) -> subprocess.Popen:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    out = open(out_path, "wb")
    kw = {} if IS_WINDOWS else {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, env=env, **kw)
    out.close()
    return proc


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def side_matches(text: str, side: dict) -> bool:
    return all(re.search(p, text, re.MULTILINE) for p in side.get("has", [])) and \
        not any(re.search(p, text, re.MULTILINE) for p in side.get("lacks", []))


def read_probe(text: str, probe: dict) -> str:
    is_in, is_out = side_matches(text, probe["in"]), side_matches(text, probe["out"])
    if is_in and not is_out:
        return "in"
    if is_out and not is_in:
        return "out"
    return "unclear"


@dataclass
class Flight:
    built: bool = False
    flew: bool = False
    answering: str = "-"
    probes: dict[str, str] = field(default_factory=dict)
    note: str = ""


@dataclass
class Runner:
    git: Git
    tickets: list[Ticket]
    clean: str
    work: Path
    preset: str
    python: list[str]
    port_base: int
    seconds: int
    keep: bool
    tree: Path = field(init=False)
    have_tree: bool = False

    def __post_init__(self) -> None:
        self.tree = self.work / "tree"

    def commit_for(self, bugs: list[Ticket]) -> str:
        if not bugs:
            return self.clean
        tree = tree_with_bugs(self.git, self.git.tree_of(self.clean), bugs)
        return self.git.commit_tree(tree, self.clean, message="together-check: " + ", ".join(b.name for b in bugs))

    def checkout(self, commit: str) -> None:
        if not self.have_tree:
            listed = self.git.out("worktree", "list", "--porcelain")
            registered = any(Path(line[9:]).resolve() == self.tree.resolve()
                             for line in listed.splitlines() if line.startswith("worktree "))
            if registered and self.tree.is_dir():
                print(f"  reusing the worktree {self.tree}")
            else:
                if self.tree.exists():
                    shutil.rmtree(self.tree, ignore_errors=True)
                self.git.run("worktree", "prune")
                self.work.mkdir(parents=True, exist_ok=True)
                self.git.run("worktree", "add", "--detach", str(self.tree), commit)
            self.have_tree = True
        self.git.run("checkout", "--force", "--detach", commit, cwd=self.tree)

    def fly_state(self, label: str, bugs: list[Ticket]) -> Flight:
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
        logs = self.work / "logs" / slug
        if logs.exists():
            shutil.rmtree(logs, ignore_errors=True)
        logs.mkdir(parents=True)
        result = Flight()
        commit = self.commit_for(bugs)
        print(f"- {label}: commit {commit[:10]} ({', '.join(b.name for b in bugs) or 'no bug'})")
        self.checkout(commit)
        ofp = self.tree / "B20SS" / "ofp"
        started = time.monotonic()
        result.built = build(ofp, self.preset, logs / "build.log")
        print(f"    build {'OK' if result.built else 'FAILED'} in {time.monotonic() - started:.0f} s")
        if not result.built:
            result.note = f"{label}: does not build (see {logs / 'build.log'})"
            return result
        self.fly(logs, result)
        return result

    def fly(self, logs: Path, result: Flight) -> None:
        b20ss = self.tree / "B20SS"
        base = free_port_base(self.port_base)
        demo_out = logs / "demo.txt"
        cmd = self.python + ["-m", "fmofp_demo", "--headless", "--seconds", str(self.seconds), "--port-base",
                             str(base), "--build", str(self.tree / "B20SS" / "ofp" / "build" / self.preset),
                             "--log-dir", str(logs / "demo-logs")]
        started = time.monotonic()
        demo = popen(cmd, b20ss, demo_out)
        texts: dict[str, str] = {}
        try:
            while not DASHBOARD_5S.search(read_text(demo_out)):
                if demo.poll() is not None or time.monotonic() - started > self.seconds + 60:
                    break
                time.sleep(0.5)
            commands = sorted({t.probe["command"] for t in self.tickets if t.probe["source"] == "cli"})
            for i, command in enumerate(commands):
                cli_out = logs / f"cli_{i + 1}.txt"
                cli = popen(self.python + ["-m", "fmofp_cli", "--port-base", str(base), "-c", command], b20ss, cli_out)
                try:
                    cli.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    kill_tree(cli)
                texts[command] = read_text(cli_out)
            remaining = self.seconds + 60 - (time.monotonic() - started)
            try:
                demo.wait(timeout=max(remaining, 1))
            except subprocess.TimeoutExpired:
                kill_tree(demo)
                result.note = f"the demo had not ended after {self.seconds + 60} s and was stopped"
        finally:
            kill_tree(demo)
        demo_text = read_text(demo_out)
        dashboard = [line for line in demo_text.splitlines() if line.startswith("t=")]
        m = ANSWERING.search(dashboard[-1]) if dashboard else None
        if m:
            result.answering = f"{m.group(1)}/{m.group(2)}"
        result.flew = demo.returncode == 0 and bool(m) and m.group(1) == m.group(2) and not result.note
        print(f"    flight on port base {base}: demo exit {demo.returncode}, {result.answering} answering, "
              f"{time.monotonic() - started:.0f} s")
        for t in self.tickets:
            text = demo_text if t.probe["source"] == "demo" else texts.get(t.probe["command"], "")
            result.probes[t.name] = read_probe(text, t.probe)

    def cleanup(self, keep_logs: bool) -> None:
        if self.keep:
            return
        if self.tree.exists() or self.have_tree:
            proc = self.git.run("worktree", "remove", "--force", str(self.tree), check=False)
            if proc.returncode != 0:
                shutil.rmtree(self.tree, ignore_errors=True)
            self.git.run("worktree", "prune", check=False)
        if keep_logs:
            for child in self.work.iterdir() if self.work.exists() else []:
                if child.name != "logs":
                    shutil.rmtree(child, ignore_errors=True)
        else:
            shutil.rmtree(self.work, ignore_errors=True)


def state_list(tickets: list[Ticket], command: str, new: str | None, alone: bool) -> list[tuple[str, list[Ticket]]]:
    states = [("clean", []), ("all bugs", tickets)]
    if command == "check":
        others = [t for t in tickets if t.name != new]
        states += [(f"all but {new}", others), (f"only {new}", [t for t in tickets if t.name == new])]
    else:
        states += [(f"all but {t.name}", [o for o in tickets if o is not t]) for t in tickets]
        if alone:
            states += [(f"only {t.name}", [t]) for t in tickets]
    return states


def print_table(tickets: list[Ticket], rows: list[tuple[str, list[Ticket], Flight]], judge: bool,
                markdown: bool) -> list[str]:
    failures = []
    header = ["state", "builds", "flies"] + [t.name for t in tickets]
    body = []
    for label, bugs, flight in rows:
        cells = [label, "yes" if flight.built else "NO", (flight.answering if flight.flew else
                                                         f"NO {flight.answering}") if flight.built else "-"]
        if flight.note:
            failures.append(flight.note)
        elif judge and flight.built and not flight.flew:
            failures.append(f"{label}: the aircraft did not fly ({flight.answering} answering)")
        for t in tickets:
            got = flight.probes.get(t.name, "-")
            expected = "in" if t in bugs else "out"
            mark = ""
            if judge and flight.built and got != expected:
                mark = "!"
                failures.append(f"{label}: {t.name} reads {got}, expected {expected}")
            cells.append(got + mark)
        body.append(cells)
    widths = [max(len(r[i]) for r in [header] + body) for i in range(len(header))]
    for r in [header] + body:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())
    if markdown:
        print()
        print("| " + " | ".join(header) + " |")
        print("|" + "|".join("---" for _ in header) + "|")
        for r in body:
            print("| " + " | ".join(r) + " |")
    return failures


# --------------------------------------------------------------------------------------------------- main

def repo_root() -> Path:
    proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, cwd=Path(__file__).parent)
    if proc.returncode != 0:
        raise UsageError("not inside a git repository")
    return Path(proc.stdout.decode().strip())


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="The SSTR together-check and merge check (root CLAUDE.md 9.6).")
    parser.add_argument("command", choices=["list", "merge", "check", "matrix", "state"])
    parser.add_argument("--sstr-dir", help="where the */probe.json files are (default: this script's folder)")
    parser.add_argument("--clean", default="HEAD", help="the clean code (default HEAD)")
    parser.add_argument("--prefer", choices=["local", "origin"], help="when a local branch and origin's differ")
    parser.add_argument("--orders", type=int, default=60, help="shuffled orders past five tickets (default 60)")
    parser.add_argument("--seed", type=int, default=2026, help="the seed of those orders (default 2026)")
    parser.add_argument("--new", help="check: the ticket being added")
    parser.add_argument("--alone", action="store_true", help="matrix: also each ticket alone")
    parser.add_argument("--bugs", help="state: these bugs in (comma-separated)")
    parser.add_argument("--fixed", help="state: every bug in but these")
    parser.add_argument("--work", help="the scratch folder (default: fmofp-together-check in the temp dir)")
    parser.add_argument("--keep", action="store_true", help="keep the worktree, build and logs (and reuse them)")
    parser.add_argument("--preset", default=default_preset(), help="the CMake preset to build")
    parser.add_argument("--python", help='the Python to fly with, e.g. "py -3.14"')
    parser.add_argument("--port-base", type=int, default=50200, help="first port base to try (default 50200)")
    parser.add_argument("--seconds", type=int, help="flight length (default max(12, 10 + 3 x cli probes))")
    parser.add_argument("--markdown", action="store_true", help="print the table again as Markdown")
    args = parser.parse_args(argv)
    if args.command == "check" and not args.new:
        parser.error("check needs --new NAME")
    if args.command == "state" and bool(args.bugs) == bool(args.fixed):
        parser.error("state needs exactly one of --bugs and --fixed")
    return args


def run(args: argparse.Namespace) -> int:
    root = repo_root()
    sstr_dir = Path(args.sstr_dir) if args.sstr_dir else Path(__file__).resolve().parent
    tickets = load_tickets(sstr_dir)
    git = Git(root)
    try:
        clean = git.commit_of(args.clean)
        if not clean:
            raise UsageError(f"--clean {args.clean}: no such commit")
        prepare(git, tickets, args.prefer)
        print(f"clean code: {args.clean} = {clean[:10]}; {len(tickets)} tickets from {sstr_dir}")
        if args.command == "list":
            for t in tickets:
                print(f"  {t.name}: bug {t.bug_ref} ({t.bug_from}) {t.bug[:7]}, fix {t.fix_ref} ({t.fix_from}) "
                      f"{t.fix[:7]}, cut from {t.base[:7]}; probe {t.probe['source']}"
                      + (f' "{t.probe["command"]}"' if t.probe["source"] == "cli" else "") + f"; {t.title}")
            return 0
        if args.command == "check" and args.new not in {t.name for t in tickets}:
            raise UsageError(f"--new {args.new}: no such ticket")
        if args.command in ("merge", "check", "matrix"):
            failures = merge_check(git, tickets, clean, args)
            if failures:
                print("RESULT: FAILED")
                for f in failures:
                    print("  - " + f)
                return 1
            if args.command == "merge":
                print("RESULT: OK")
                return 0
            print("merge check: OK; now the builds and flights")
        return fly_states(git, tickets, clean, args)
    finally:
        git.close()


def fly_states(git: Git, tickets: list[Ticket], clean: str, args: argparse.Namespace) -> int:
    if args.command == "state":
        bugs = pick(tickets, args.bugs) if args.bugs else [t for t in tickets if t not in pick(tickets, args.fixed)]
        states = [("state", bugs)]
    else:
        states = state_list(tickets, args.command, args.new, args.alone)
    cli_commands = {t.probe["command"] for t in tickets if t.probe["source"] == "cli"}
    seconds = args.seconds or max(12, 10 + 3 * len(cli_commands))
    python = pick_python(args.python)
    print(f"Python for the flights: {' '.join(python)}; preset {args.preset}; flights of {seconds} s")
    work = Path(args.work) if args.work else Path(tempfile.gettempdir()) / "fmofp-together-check"
    runner = Runner(git, tickets, clean, work, args.preset, python, args.port_base, seconds, args.keep)
    rows: list[tuple[str, list[Ticket], Flight]] = []
    failed = True
    started = time.monotonic()
    try:
        for label, bugs in states:
            rows.append((label, bugs, runner.fly_state(label, bugs)))
        print(f"\n{len(rows)} states in {(time.monotonic() - started) / 60:.1f} min")
        failures = print_table(tickets, rows, judge=args.command != "state", markdown=args.markdown)
        if args.command == "state":
            failed = not all(f.built for _, _, f in rows)
        else:
            failed = bool(failures)
            print("RESULT: FAILED" if failed else "RESULT: OK")
            for f in failures:
                print("  - " + f)
        if failed or args.keep:
            print(f"the flights' outputs are in {work / 'logs'}")
        if args.keep:
            print(f"the tree is {runner.tree}, the build {runner.tree / 'B20SS' / 'ofp' / 'build' / args.preset}")
        return 1 if failed else 0
    finally:
        runner.cleanup(keep_logs=failed)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run(args)
    except UsageError as exc:
        print(f"together_check: {exc}", file=sys.stderr)
        return 2
    except CheckFailed as exc:
        print(f"RESULT: FAILED\n  - {exc}")
        return 1
    except KeyboardInterrupt:
        print("together_check: interrupted; the scratch worktree and the aircraft were cleaned up", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
