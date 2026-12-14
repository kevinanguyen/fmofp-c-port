"""The autopilot flies its targets (ICD v1.33): the flight management, flight control and engine computers against
the plant's flight dynamics, over the bus. Needs FMOFP_BC, FMOFP_FCS, FMOFP_FMS and FMOFP_ENGINE (CI sets them).
"""

import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(50800)
FCS_RT, FMS_RT, ENG_RT = 5, 12, 3
FRAMES = 4600            # a minute and a half of flight
ENGAGE_FRAME = 100
RELEASE_FRAME = 4500


def turn(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


@needs("FMOFP_BC", "FMOFP_FCS", "FMOFP_FMS", "FMOFP_ENGINE")
class AutopilotFliesTest(unittest.TestCase):
    def test_heading_altitude_and_airspeed_are_captured_and_held(self):
        model = PlantModel(seed=7, dynamics=True)
        heading = (model.heading + 45.0) % 360.0
        altitude = round(model.altitude + 1000.0)
        airspeed = round(model.speed - 20.0)
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_autopilot_"), "commands.txt")
        commands = [
            (ENGAGE_FRAME, m.FmsNavUpdateCmd(cmd_seq=201, heading_present=True, heading=heading, altitude_present=True,
                                             altitude=float(altitude), airspeed_present=True, airspeed=float(airspeed))),
            (RELEASE_FRAME, m.FmsNavUpdateCmd(cmd_seq=202, disengage=True)),
        ]
        with open(script, "w", encoding="utf-8") as f:
            for frame, command in commands:
                status, words = command.encode()
                self.assertEqual(Status.OK, status)
                f.write(f"{frame} {FMS_RT} {m.FmsNavUpdateCmd.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words) + "\n")

        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        stop = threading.Event()
        track = []

        def pump():
            while not stop.is_set():
                if plant.poll(0.005):
                    track.append((plant.syncs, model.heading, model.altitude, model.speed, model.roll, model.pitch))

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        partitions = [subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
                      for name in ("FMOFP_FCS", "FMOFP_FMS", "FMOFP_ENGINE")]
        time.sleep(0.5)
        rts = [str(x) for rt in (27, FCS_RT, FMS_RT, ENG_RT) for x in ("--rt", rt)]
        bc = subprocess.Popen([os.environ["FMOFP_BC"], *rts, "--port-base", str(PORT_BASE), "--frames", str(FRAMES),
                               "--timeout-ms", "20", "--script", script],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        try:
            output, _ = bc.communicate(timeout=600)
        finally:
            stop.set()
            thread.join(timeout=2)
            for p in partitions:
                p.kill()
                p.wait(timeout=10)
                p.stdout.close()
            plant.shutdown()
        self.assertEqual(0, bc.returncode, output)

        held = [t for t in track if RELEASE_FRAME - 500 <= t[0] < RELEASE_FRAME]
        self.assertTrue(held)
        self.assertLess(max(abs(turn(t[1], heading)) for t in held), 2.0, "the heading is held")
        self.assertLess(max(abs(t[2] - altitude) for t in held), 60.0, "the altitude is held")
        self.assertLess(max(abs(t[3] - airspeed) for t in held), 4.0, "the airspeed is held")
        self.assertLess(max(abs(t[4]) for t in track), 36.0, "no bank beyond the autopilot's limit")
        self.assertLess(max(abs(t[5]) for t in track), 17.0, "nor pitch")
        self.assertLess(max(t[2] for t in track), altitude + 150.0, "no overshoot worth the name")


if __name__ == "__main__":
    unittest.main()
