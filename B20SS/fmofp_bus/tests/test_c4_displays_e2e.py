"""Finishing plan C4 over the real bus (ICD v1.42): the autopilot's targets reach the PFD's terminal, the mission
briefing's texts reach the TSD's, and the debug prompt's `fdr` collects the flight data recorder's dump."""
import os
import subprocess
import threading
import time
import unittest

from fmofp_bus.briefing import brief_command
from fmofp_bus.command_port import CommandClient
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import BriefingCommand
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_cli.cli import DebugCli
from fmofp_display.app import pfd_terminal, tsd_terminal
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.systems_feed import SystemsFeed
from fmofp_plant.plant import PlantModel, PlantTerminal
from fmofp_recorder.view import RecordingView

PORT_BASE = free_port_base(51350)
PARTITIONS = ("FMOFP_FCS", "FMOFP_NAV", "FMOFP_FMS", "FMOFP_MISSION", "FMOFP_FDM")


@needs("FMOFP_BC", *PARTITIONS)
class C4DisplaysTest(unittest.TestCase):
    def setUp(self):
        self.view = RecordingView(PORT_BASE)
        self.assertEqual(Status.OK, self.view.open())
        self.view.start()
        self.client = CommandClient(PORT_BASE)
        self.assertEqual(Status.OK, self.client.open())
        self.plant = PlantTerminal(PlantModel(seed=42, weather=False, traffic=False, ground=False), PORT_BASE)
        self.assertEqual(Status.OK, self.plant.init())
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.pump, daemon=True)
        self.thread.start()
        self.pfd = pfd_terminal(PORT_BASE)
        self.tsd = tsd_terminal(PORT_BASE)
        self.assertEqual(Status.OK, self.pfd.start())
        self.assertEqual(Status.OK, self.tsd.start())
        self.procs = [subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=binary_env())
                      for name in PARTITIONS]
        time.sleep(0.3)
        rts = (27, 5, 7, 12, 6, 23, 11, 16)
        self.bc = subprocess.Popen(
            [os.environ["FMOFP_BC"]] + [a for rt in rts for a in ("--rt", str(rt))]
            + ["--port-base", str(PORT_BASE), "--frames", "2000", "--timeout-ms", "40"],
            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=binary_env())

    def pump(self):
        while not self.stop.is_set():
            self.plant.poll(0.005)

    def tearDown(self):
        self.bc.kill()
        self.bc.wait(timeout=10)
        self.stop.set()
        self.thread.join(timeout=2)
        for proc in self.procs:
            proc.kill()
            proc.wait(timeout=10)
        self.pfd.stop()
        self.tsd.stop()
        self.plant.shutdown()
        self.client.close()
        self.view.close()

    def wait_for(self, what, ready, timeout_s=15.0):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            value = ready()
            if value:
                return value
            time.sleep(0.1)
        self.fail(f"timed out waiting for {what}")

    def test_the_three_new_paths(self):
        self.assertTrue(self.view.wait_for_frame(100, 15.0), "the controller is not running")
        flight = FlightDataFeed(self.pfd)
        systems = SystemsFeed(self.tsd)
        self.assertTrue(self.client.send(m.FmsNavUpdateCmd(altitude=20000.0, altitude_present=True)).queued)
        targets = self.wait_for("the PFD's altitude target", lambda: flight.autopilot_targets())
        self.assertEqual(20000.0, targets["altitude"])
        self.assertNotIn("heading", targets)
        self.assertTrue(self.client.send(brief_command(BriefingCommand.ADD_OBJECTIVE, "Hold the bridge")).queued)
        brief = self.wait_for("the briefing", lambda: (systems.briefing() or {}).get("objectives"))
        self.assertEqual(["Hold the bridge"], brief)
        self.assertIn("Objective 1: Hold the bridge", systems.briefing_text())
        lines = []
        cli = DebugCli(self.view, self.client, out=lines.append)
        try:
            cli.execute("fdr 3")
        finally:
            cli.close()
        self.assertIn("flight data recorder dump 1", "\n".join(lines))
        self.assertEqual(3, sum(1 for line in lines if "altitude" in line and "airspeed" in line), lines)


if __name__ == "__main__":
    unittest.main()
