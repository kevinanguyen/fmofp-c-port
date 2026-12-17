"""The one-command demo: its scripted flight is valid bus traffic, its dashboard reads the monitor, and with the
binaries it runs the whole aircraft headless for a few seconds."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest

from fmofp_bus.command_word import CommandWord, decode_status_word
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import FmsFlightMode, GcasStatus, Ssm, TerminalState, WeatherMode
from fmofp_bus.monitor import MonitorRecord
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_demo import demo
from fmofp_demo.demo import (B20SS, DISPLAYS, PARTITIONS, PLANT_RT, SYNC_HZ, SYNC_MODE_CODE, Dashboard, binaries,
                             default_build_dir, default_events, event_frame, missing_binaries, script_lines)

PORT_BASE = free_port_base(63000)


class ScriptedFlightTest(unittest.TestCase):
    def test_every_event_is_a_valid_command_in_time_order(self):
        events = default_events()
        lines = script_lines(events)
        self.assertTrue(lines[0].startswith("#"))
        self.assertEqual(len(events), len(lines) - 1)
        for event, line in zip(events, lines[1:]):
            frame, rt, sa, *words = line.split()
            self.assertEqual(event_frame(event), int(frame))
            self.assertEqual((event.message.RT, event.message.SUBADDRESS), (int(rt), int(sa)))
            status, back = type(event.message).decode([int(w, 16) for w in words])
            self.assertEqual(Status.OK, status, event.what)
            self.assertEqual(event.message.cmd_seq, back.cmd_seq)
            self.assertGreaterEqual(event.message.cmd_seq, 201, "clear of the radar display window's own numbering")
        self.assertEqual([e.seconds for e in events], sorted(e.seconds for e in events))
        first = next(e.message for e in events if isinstance(e.message, m.RdrWxModeCmd))
        self.assertEqual((WeatherMode.SURVEILLANCE, 200.0), (first.requested_mode, first.range_km))

    def test_the_binaries_are_named_per_partition(self):
        paths = binaries(os.path.join("build", "x"))
        self.assertEqual({"bc", "fcs", "nav", "fms", "radar", "engine", "mission", "comms", "defensive", "sensor",
                          "power", "surfaces", "ecs", "hydraulics", "airframe", "fdm", "avionics", "cas", "stores"},
                         set(paths))
        self.assertEqual(len(paths), len(missing_binaries(paths)), "a build directory that does not exist")
        self.assertEqual([5, 7, 12, 9, 3, 6, 2, 22, 10, 8, 21, 4, 19, 20, 23, 1, 26, 28], [rt for _, rt in PARTITIONS])
        self.assertEqual([15, 11, 13, 14, 16, 17], [rt for _, rt in DISPLAYS])
        self.assertEqual(27, PLANT_RT)

    def test_the_demo_flies_the_optimised_build_when_there_is_one(self):
        """`<preset>-release` (unit 30) is preferred once its bus controller exists; otherwise the debug build."""
        preset = {"win32": "windows-ucrt64", "darwin": "macos-clang"}.get(sys.platform, "linux-gcc")
        exe = ".exe" if sys.platform == "win32" else ""
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(os.path.join(root, preset), default_build_dir(root), "nothing built: the debug directory")
            os.makedirs(os.path.join(root, preset + "-release", "bc"))
            self.assertEqual(os.path.join(root, preset), default_build_dir(root), "configured, not built")
            with open(os.path.join(root, preset + "-release", "bc", "fmofp_bc" + exe), "w", encoding="ascii"):
                pass
            self.assertEqual(os.path.join(root, preset + "-release"), default_build_dir(root))
        self.assertTrue(default_build_dir().startswith(os.path.join(B20SS, "ofp", "build", preset)))


def transmit(rt, subaddress, message):
    status, words = message.encode()
    assert status == Status.OK, status
    _, status_word = decode_status_word(rt << 11)
    return MonitorRecord(1, CommandWord(rt=rt, transmit=True, subaddress=subaddress, count_or_mode=len(words)),
                         status=status_word, received=words)


class DashboardTest(unittest.TestCase):
    def test_frames_messages_and_silent_terminals(self):
        dash = Dashboard([PLANT_RT, m.FmsStatus.RT, m.FcsStatus.RT])
        sync = MonitorRecord(1, CommandWord(rt=31, transmit=False, subaddress=0, count_or_mode=SYNC_MODE_CODE))
        for _ in range(3):
            dash.take(sync, 0.5)
        self.assertEqual(2, dash.frame, "frames count from zero")
        flight = m.FmsFlightData(altitude_ssm=Ssm.NORMAL, airspeed_ssm=Ssm.NORMAL, heading_ssm=Ssm.NORMAL,
                                 altitude=10000.0, airspeed=497.0, heading=2.0, flight_mode=FmsFlightMode.COMBAT)
        dash.take(transmit(m.FmsStatus.RT, m.FmsFlightData.SUBADDRESS, flight), 1.0)
        dash.take(transmit(m.FcsStatus.RT, m.FcsGcasAlerts.SUBADDRESS, m.FcsGcasAlerts(status=GcasStatus.WARNING,
                                                                                        terrain=True)), 1.0)
        unanswered = MonitorRecord(2, CommandWord(rt=PLANT_RT, transmit=True, subaddress=1, count_or_mode=11))
        dash.take(unanswered, 1.0)
        line = dash.line(1.0, 1.0)
        self.assertIn("alt 10000 ft  ias 497 kt  hdg 002  COMBAT", line)
        self.assertIn("GCAS WARNING TERRAIN", line)
        self.assertIn("2/3 answering (silent: plant)", line)
        self.assertEqual([m.FmsStatus.RT, m.FcsStatus.RT], dash.answering(1.0))
        self.assertEqual([], dash.answering(10.0), "an answer ages out")
        term = m.TermStatus(state=TerminalState.NORMAL, healthy=True)
        dash.take(transmit(m.FcsStatus.RT, m.TermStatus.SUBADDRESS, term), 1.0)
        self.assertEqual(TerminalState.NORMAL, dash.latest[(m.TermStatus, m.FcsStatus.RT)].state)


@needs("FMOFP_BC", "FMOFP_FMS")
class VersionTest(unittest.TestCase):
    """Every bus program answers --version with its release, its commit and its ICD (punch list Q9)."""

    def test_every_program_the_demo_runs_answers_version(self):
        from fmofp_bus.icd.messages import ICD_MAJOR, ICD_MINOR
        from fmofp_demo import demo as demo_module
        build = os.path.dirname(os.path.dirname(os.environ["FMOFP_BC"]))
        paths = binaries(build)
        reference = demo_module.program_version(paths["bc"])
        self.assertIsNotNone(reference, "fmofp_bc --version")
        self.assertRegex(reference, r"^fmofp_bc \d+\.\d+\.\d+ \(commit [0-9a-z-]+, ICD \d+\.\d+ \w+\)$")
        self.assertIn(f"ICD {ICD_MAJOR}.{ICD_MINOR} ", reference, "the ICD the C++ was generated from")
        for name, path in paths.items():
            version = demo_module.program_version(path)
            self.assertIsNotNone(version, name)
            self.assertTrue(version.startswith(f"fmofp_{name} "), version)
            self.assertEqual(reference.split(" ", 1)[1], version.split(" ", 1)[1], f"{name} built as the rest")
        self.assertEqual(1, len(demo_module.version_report(paths)), "no program reported as built otherwise")


class PortCheckTest(unittest.TestCase):
    """The demo checks its bus's ports before it starts anything (a reserved or taken range gave every C++
    partition its own start-up error before)."""

    def test_a_taken_port_is_named_and_a_free_base_suggested(self):
        import socket

        from fmofp_demo import demo as demo_module
        base = free_port_base(62700)
        self.assertEqual([], demo_module.blocked_ports(base), "the base the helper chose must be free")
        holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            holder.bind(("127.0.0.1", base + 12))  # where the FMS would answer
            self.assertEqual([base + 12], demo_module.blocked_ports(base))
            advice = demo_module.port_advice(base, [base + 12])
            self.assertIn(str(base + 12), advice)
            self.assertIn("--port-base", advice)
        finally:
            holder.close()
        self.assertEqual([], demo_module.blocked_ports(base), "the port is free again once released")

    def test_the_demo_refuses_to_start_on_a_blocked_base(self):
        import socket

        base = free_port_base(62600)
        holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            holder.bind(("127.0.0.1", base + 5))
            result = subprocess.run([sys.executable, "-m", "fmofp_demo", "--port-base", str(base), "--headless",
                                     "--seconds", "1"], cwd=B20SS, capture_output=True, text=True, timeout=120,
                                    env=binary_env())
        finally:
            holder.close()
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("cannot be bound", result.stderr)
        self.assertNotIn("init failed", result.stdout + result.stderr, "nothing was started")


class RestartTest(unittest.TestCase):
    def test_a_program_that_exits_is_started_again_up_to_the_limit(self):
        log_dir = tempfile.mkdtemp(prefix="fmofp_restart_")
        programs = demo.Programs(log_dir, dict(os.environ))
        self.addCleanup(programs.stop_all)
        programs.start("comms", [sys.executable, "-c", "print('up'); raise SystemExit(7)"])
        for attempt in (1, 2):
            programs.children[-1][1].wait(timeout=60)
            self.assertEqual([("comms", 7)], programs.exited())
            self.assertTrue(programs.restart("comms", 2))
            self.assertEqual({"comms": attempt}, programs.restarts)
            self.assertEqual(1, len(programs.children))
        programs.children[-1][1].wait(timeout=60)
        self.assertFalse(programs.restart("comms", 2), "a third time is over the limit")
        with open(os.path.join(log_dir, "comms.log"), encoding="utf-8") as f:
            self.assertEqual(3, f.read().count("up"), "the log keeps every start")

    def test_a_limit_of_none_starts_nothing_again(self):
        programs = demo.Programs(tempfile.mkdtemp(prefix="fmofp_restart_"), dict(os.environ))
        self.addCleanup(programs.stop_all)
        programs.start("comms", [sys.executable, "-c", "pass"]).wait(timeout=60)
        self.assertFalse(programs.restart("comms", 0))


@needs("FMOFP_BC", "FMOFP_FCS", "FMOFP_NAV", "FMOFP_FMS", "FMOFP_RADAR", "FMOFP_ENGINE")
@unittest.skipUnless(importlib.util.find_spec("PyQt6"), "PyQt6 is needed for the display programs")
class DemoRunTest(unittest.TestCase):
    def test_the_whole_aircraft_runs_headless_for_ten_seconds(self):
        # Ten seconds, not eight: the last event asserted below fires at 7 s and reaches the dashboard's t=8 s
        # line, which a slow CI runner did not get to print before an 8 s run ended (run 42728027159).
        build = os.path.dirname(os.path.dirname(os.environ["FMOFP_BC"]))
        log_dir = tempfile.mkdtemp(prefix="fmofp_demo_")
        env = binary_env()
        env["PYTHONIOENCODING"] = "utf-8"
        # The demo's output goes to a file: a pipe nobody reads while the client below runs would fill.
        output_path = os.path.join(log_dir, "demo_output.txt")
        with open(output_path, "w", encoding="utf-8") as sink:
            demo = subprocess.Popen(
                [sys.executable, "-m", "fmofp_demo", "--port-base", str(PORT_BASE), "--seconds", "10", "--headless",
                 "--build", build, "--log-dir", log_dir, "--seed", "4"],
                stdout=sink, stderr=subprocess.STDOUT, env=env, cwd=B20SS)
            try:
                # Beside the running demo, as the documents say to use it: the debug prompt, one shot. Until v1.24
                # it could not start here at all (the demo's dashboard holds the one fixed monitor port), and
                # where it could start it answered before it had seen the bus.
                time.sleep(5.0)
                client = subprocess.run(
                    [sys.executable, "-m", "fmofp_cli", "--port-base", str(PORT_BASE), "--wait", "20", "-c", "frame",
                     "-c", "terminals"], capture_output=True, text=True, timeout=120, env=env, cwd=B20SS)
            finally:
                try:
                    demo.wait(timeout=240)
                except subprocess.TimeoutExpired:
                    demo.kill()
                    demo.wait(timeout=30)
        with open(output_path, encoding="utf-8", errors="replace") as f:
            output = f.read()
        self.assertEqual(0, demo.returncode, output)
        beside = client.stdout + client.stderr
        self.assertEqual(0, client.returncode, beside)
        self.assertRegex(beside, r"frame \d+ \(\d+\.\d s on the bus\)")
        self.assertIn(": 25 terminals", beside)
        # Until v1.24 none of the terminals it listed had a status yet. A slow CI runner may miss a poll or two.
        self.assertLess(beside.count("no TERM_STATUS yet"), 12, beside)
        # The radar computer's start-up report, printed once before the first dashboard line.
        self.assertIn("start-up report:\n" + "\n".join("  radar: " + name + " initialized" for name in (
            "weather radar", "targeting radar", "SAR radar", "terrain-following radar", "AEWC radar",
            "all radars")) + "\n", output)
        self.assertEqual(1, output.count("start-up report:"))
        self.assertLess(output.index("start-up report:"), output.index("answering"))
        self.assertIn(">> t=2 s: weather radar on", output)
        self.assertIn(">> t=3 s: terrain-following radar on", output)
        self.assertIn("25/25 answering", output)
        self.assertIn("DEF chaff 60 flares 30 ECM STANDBY rwr", output)
        self.assertIn("SNS NOMINAL", output)
        self.assertIn("PWR gen ", output)
        self.assertIn("FSF ail ", output)
        self.assertIn("HYD ", output)
        self.assertIn("gear RETRACTED", output)
        self.assertIn("FDR ", output)
        self.assertIn("AVN ", output)
        self.assertIn(">> t=1 s: mission: route loaded", output)
        self.assertIn("MSN INGRESS wp 1/3", output)  # three waypoints loaded in the first two seconds
        self.assertIn("COM 243.000", output)
        self.assertIn("GCAS ", output)
        self.assertIn("N1 ", output)
        self.assertIn("WX SURVEILLANCE", output)
        self.assertIn("TFR TERRAIN_FOLLOWING", output)
        self.assertIn(f"bc: frames={10 * SYNC_HZ}", output)
        self.assertIn("bc exit 0", output)
        self.assertTrue(os.path.isfile(os.path.join(log_dir, "events.txt")))


if __name__ == "__main__":
    unittest.main()
