"""Attitude commands and maneuvers reach the aircraft (ICD v1.34): the flight management and flight control computers
against the plant's flight dynamics, over the bus. Needs FMOFP_BC, FMOFP_FCS and FMOFP_FMS (CI sets them).
"""

import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import Maneuver
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(50900)
FCS_RT, FMS_RT = 5, 12
FRAMES = 2000            # forty seconds of flight
HOLD = 100               # attitude: 20 degrees left, 5 up
BREAK = 700              # BREAK_RIGHT: NORMAL holds the bank to 30
RELEASE = 1200
LEVEL = 1400


@needs("FMOFP_BC", "FMOFP_FCS", "FMOFP_FMS")
class AttitudeFliesTest(unittest.TestCase):
    def test_a_held_attitude_and_a_maneuver_are_flown_and_released(self):
        model = PlantModel(seed=7, dynamics=True)
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_attitude_"), "commands.txt")
        commands = [
            (HOLD, m.FmsAttitudeCmd(cmd_seq=201, roll_present=True, roll=-20.0, pitch_present=True, pitch=5.0)),
            (BREAK, m.FmsManeuverCmd(cmd_seq=201, maneuver=Maneuver.BREAK_RIGHT)),
            (RELEASE, m.FmsAttitudeCmd(cmd_seq=202, disengage=True)),
            (LEVEL, m.FmsAttitudeCmd(cmd_seq=203, roll_present=True, roll=0.0, pitch_present=True, pitch=0.0)),
        ]
        with open(script, "w", encoding="utf-8") as f:
            for frame, command in commands:
                status, words = command.encode()
                self.assertEqual(Status.OK, status)
                f.write(f"{frame} {FMS_RT} {command.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words) + "\n")

        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        stop = threading.Event()
        track = {}

        def pump():
            while not stop.is_set():
                if plant.poll(0.005):
                    track[plant.syncs] = (model.roll, model.pitch, model.heading)

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        partitions = [subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
                      for name in ("FMOFP_FCS", "FMOFP_FMS")]
        time.sleep(0.5)
        rts = [str(x) for rt in (27, FCS_RT, FMS_RT) for x in ("--rt", rt)]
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

        def between(first, last):
            seen = [track[frame] for frame in range(first, last) if frame in track]
            self.assertTrue(seen, f"no flight between frames {first} and {last}")
            return seen

        for roll, pitch, _ in between(BREAK - 100, BREAK):
            self.assertAlmostEqual(-20.0, roll, delta=1.5)
            self.assertAlmostEqual(5.0, pitch, delta=1.0)
        broken = between(RELEASE - 100, RELEASE)
        for roll, pitch, _ in broken:
            self.assertAlmostEqual(30.0, roll, delta=1.5)
            self.assertAlmostEqual(5.0, pitch, delta=1.0, msg="the maneuver names no pitch: it stays held")
        self.assertGreater((broken[-1][2] - broken[0][2]) % 360.0, 4.0, "turning right")
        self.assertLess((broken[-1][2] - broken[0][2]) % 360.0, 40.0)
        free = between(LEVEL - 100, LEVEL)
        self.assertLess(max(t[0] for t in free) - min(t[0] for t in free), 1.0, "released: the bank stays where it was")
        for roll, pitch, _ in between(FRAMES - 100, FRAMES):
            self.assertAlmostEqual(0.0, roll, delta=1.5)
            self.assertAlmostEqual(0.0, pitch, delta=1.0)


if __name__ == "__main__":
    unittest.main()
