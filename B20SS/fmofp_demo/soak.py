"""A long flight of the whole aircraft, watched for what grows (punch list C6).

    py -m fmofp_demo.soak [--minutes 240] [--out DIR] [--port-base N] [--build DIR]
                          [--sample-s 60] [--warmup-min 10] [--scenario-every-min 10]

Flies `py -m fmofp_demo --headless --record` for the time asked, runs the training scenario beside it every so
often (`py -m fmofp_scenario`, through the controller's command port), and once a sample period writes every
program's resident memory and handle count (or open file descriptors on Linux) to `samples.csv`, with the size
of the logs and the recorder's databases. At the end it judges, from the first sample after the warm-up to the
last: a program whose memory grew by more than `--growth-limit` of itself and by more than 20 MB, or whose
handles grew by half and by more than 200, is reported as leaking. It also reads the controller's closing lines
(frames, overruns) from the demo's log. `summary.json` and the printed table hold the result; the exit code is 0
only when the demo ran to its end and nothing leaked.

Needs nothing beyond the standard library: the process table comes from PowerShell's Get-CimInstance on Windows
and from /proc on Linux.
"""

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import time

from fmofp_demo.demo import B20SS

GROWTH_LIMIT = 0.25            # of a program's own memory after the warm-up
GROWTH_FLOOR_BYTES = 20 << 20  # and at least this much: small programs wobble by a few MB
HANDLE_GROWTH_LIMIT = 0.5
HANDLE_GROWTH_FLOOR = 200
SCENARIO = os.path.join("FMOFP", "Interfaces", "scenarios", "trainingScenario.xml")
BC_FRAMES = re.compile(r"bc: frames=(\d+) overruns=(\d+) worst_frame_us=(\d+)")


def process_table():
    """Every process as {pid, ppid, command, rss, handles} (rss in bytes; handles are file descriptors on Linux)."""
    if sys.platform == "win32":
        script = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,WorkingSetSize,"
                  "HandleCount,CommandLine | ConvertTo-Csv -NoTypeInformation")
        text = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                              capture_output=True, text=True, timeout=120).stdout
        rows = []
        for row in csv.DictReader(io.StringIO(text)):
            try:
                rows.append({"pid": int(row["ProcessId"]), "ppid": int(row["ParentProcessId"]),
                             "command": row.get("CommandLine") or "", "rss": int(row["WorkingSetSize"] or 0),
                             "handles": int(row["HandleCount"] or 0)})
            except (KeyError, ValueError):
                continue
        return rows
    rows = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/stat", encoding="utf-8") as f:
                stat = f.read()
            ppid = int(stat[stat.rindex(")") + 2:].split()[1])
            with open(f"/proc/{entry}/cmdline", "rb") as f:
                command = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
            rss = 0
            with open(f"/proc/{entry}/status", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        rss = int(line.split()[1]) * 1024
            handles = len(os.listdir(f"/proc/{entry}/fd"))
        except (OSError, ValueError):
            continue
        rows.append({"pid": int(entry), "ppid": ppid, "command": command, "rss": rss, "handles": handles})
    return rows


def descendants(table, root):
    """The rows of `root` and every process below it."""
    children = {}
    for row in table:
        children.setdefault(row["ppid"], []).append(row)
    out = []
    todo = [root]
    while todo:
        pid = todo.pop()
        for row in children.get(pid, []):
            if row["pid"] != pid:
                out.append(row)
                todo.append(row["pid"])
    return out


def label(command):
    """A short, stable name for a program: its executable, or the module a Python program runs (with its first
    argument for the display programs, which are one module six times)."""
    parts = command.replace('"', " ").split()
    if "-m" in parts:
        i = parts.index("-m")
        module = parts[i + 1] if i + 1 < len(parts) else "python"
        if module == "fmofp_display" and i + 2 < len(parts):
            return f"fmofp_display {parts[i + 2]}"
        return module
    if "multiprocessing" in command or "spawn_main" in command:
        return "python helper"
    # The program's path may hold spaces: take the quoted string, or everything up to ".exe".
    quoted = re.match(r'\s*"([^"]+)"', command)
    unquoted = re.match(r"\s*(.+?\.exe)(?=\s|$)", command, re.IGNORECASE)
    program = quoted.group(1) if quoted else unquoted.group(1) if unquoted else parts[0] if parts else "?"
    exe = re.split(r"[\\/]", program)[-1]  # either separator, whatever the host
    return exe[:-4] if exe.lower().endswith(".exe") else exe


def dir_bytes(path):
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(folder, name))
            except OSError:
                pass
    return total


def judge(samples, warmup_s):
    """Per program, from the first sample after the warm-up to the last: memory and handles then and at the end,
    and whether either grew past its limit. `samples` are dicts with t, program, rss and handles; several rows of
    one program at one time (the display helpers) are summed."""
    by_program = {}
    for s in samples:
        if s["t"] < warmup_s:
            continue
        at = by_program.setdefault(s["program"], {})
        rss, handles = at.get(s["t"], (0, 0))
        at[s["t"]] = (rss + s["rss"], handles + s["handles"])
    verdict = {}
    for program, series in sorted(by_program.items()):
        times = sorted(series)
        (rss0, h0), (rss1, h1) = series[times[0]], series[times[-1]]
        peak = max(r for r, _ in series.values())
        memory_leak = rss1 - rss0 > max(GROWTH_FLOOR_BYTES, GROWTH_LIMIT * rss0)
        handle_leak = h1 - h0 > max(HANDLE_GROWTH_FLOOR, HANDLE_GROWTH_LIMIT * h0)
        verdict[program] = {"samples": len(times), "rss_start": rss0, "rss_end": rss1, "rss_peak": peak,
                            "handles_start": h0, "handles_end": h1, "leak": bool(memory_leak or handle_leak)}
    return verdict


def controller_summary(log_dir):
    """The controller's closing line (frames, overruns, worst frame) from the demo's bc.log, or None."""
    path = os.path.join(log_dir, "bc.log")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        matches = BC_FRAMES.findall(f.read())
    if not matches:
        return None
    frames, overruns, worst = map(int, matches[-1])
    return {"frames": frames, "overruns": overruns, "worst_frame_us": worst}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="py -m fmofp_demo.soak", description=__doc__.split("\n\n")[0])
    parser.add_argument("--minutes", type=float, default=240.0)
    parser.add_argument("--out", default=os.path.join(B20SS, "logs", "soak"))
    parser.add_argument("--port-base", type=int, default=51000)
    parser.add_argument("--build", default=None, help="the C++ build the demo flies (its default otherwise)")
    parser.add_argument("--sample-s", type=float, default=60.0)
    parser.add_argument("--warmup-min", type=float, default=10.0)
    parser.add_argument("--scenario-every-min", type=float, default=10.0, help="0: no scenario")
    args = parser.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    demo_logs = os.path.join(args.out, "demo")
    seconds = args.minutes * 60.0
    demo_cmd = [sys.executable, "-m", "fmofp_demo", "--headless", "--seconds", str(int(seconds)), "--port-base",
                str(args.port_base), "--log-dir", demo_logs, "--record", os.path.join(args.out, "recorder"),
                "--seed", "7"]
    if args.build:
        demo_cmd += ["--build", args.build]
    with open(os.path.join(args.out, "demo_output.txt"), "w", encoding="utf-8") as demo_out:
        demo = subprocess.Popen(demo_cmd, stdout=demo_out, stderr=subprocess.STDOUT, cwd=B20SS)
        samples = []
        scenario = None
        scenarios_run = 0
        start = time.monotonic()
        next_sample = start
        next_scenario = start + 60.0 if args.scenario_every_min > 0 else float("inf")
        with open(os.path.join(args.out, "samples.csv"), "w", newline="", encoding="utf-8") as raw:
            writer = csv.writer(raw)
            writer.writerow(["t_s", "program", "pid", "rss_bytes", "handles", "logs_bytes"])
            while demo.poll() is None:
                now = time.monotonic()
                if now >= next_scenario and (scenario is None or scenario.poll() is not None):
                    scenario = subprocess.Popen(
                        [sys.executable, "-m", "fmofp_scenario", SCENARIO, "--speed", "10", "--port-base",
                         str(args.port_base)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=B20SS)
                    scenarios_run += 1
                    next_scenario = now + args.scenario_every_min * 60.0
                if now >= next_sample:
                    t = round(now - start, 1)
                    logs = dir_bytes(args.out)
                    for row in descendants(process_table(), demo.pid):
                        program = label(row["command"])
                        if program in ("powershell", "conhost", "fmofp_scenario"):
                            continue
                        samples.append({"t": t, "program": program, "rss": row["rss"], "handles": row["handles"]})
                        writer.writerow([t, program, row["pid"], row["rss"], row["handles"], logs])
                    raw.flush()
                    next_sample += args.sample_s
                time.sleep(1.0)
        if scenario is not None and scenario.poll() is None:
            scenario.kill()

    verdict = judge(samples, args.warmup_min * 60.0)
    summary = {"minutes": args.minutes, "demo_exit": demo.returncode, "scenarios_run": scenarios_run,
               "controller": controller_summary(demo_logs), "logs_bytes": dir_bytes(args.out), "programs": verdict}
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"soak: {args.minutes:g} min, demo exit {demo.returncode}, {scenarios_run} scenarios, "
          f"controller {summary['controller']}, logs {summary['logs_bytes'] / (1 << 20):.1f} MB")
    for program, v in verdict.items():
        print(f"  {program:28s} rss {v['rss_start'] >> 20:5d} -> {v['rss_end'] >> 20:5d} MB (peak "
              f"{v['rss_peak'] >> 20} MB)  handles {v['handles_start']:5d} -> {v['handles_end']:5d}"
              f"{'  LEAK?' if v['leak'] else ''}")
    leaking = [p for p, v in verdict.items() if v["leak"]]
    if leaking:
        print("soak: growing past the limits: " + ", ".join(leaking))
    return 0 if demo.returncode == 0 and not leaking and verdict else 1


if __name__ == "__main__":
    sys.exit(main())
