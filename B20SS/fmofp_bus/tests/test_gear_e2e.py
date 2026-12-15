"""The landing gear over the bus (ICD v1.37): the airframe terminal's command moves the plant's gear, which takes
seconds to travel and is sensed back. Needs FMOFP_BC and FMOFP_AIRFRAME (CI sets them).
"""

import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import AirframeCommand, GearPosition, GearState
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(51200)
AFR_RT = 20
DEPLOY, FRAMES = 100, 800


@needs("FMOFP_BC", "FMOFP_AIRFRAME")
class GearTest(unittest.TestCase):
    def test_the_gear_travels_and_is_sensed(self):
        model = PlantModel(seed=7)
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_gear_"), "commands.txt")
        command = m.AfrCmd(cmd_seq=201, command=AirframeCommand.GEAR_DEPLOY)
        status, words = command.encode()
        self.assertEqual(Status.OK, status)
        with open(script, "w", encoding="utf-8") as f:
            f.write(f"{DEPLOY} {AFR_RT} {command.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words) + "\n")

        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        stop = threading.Event()
        track = []

        def pump():
            while not stop.is_set():
                if plant.poll(0.005):
                    status, got, _ = plant.process.terminal.get_received(m.PlantGearCmd.SUBADDRESS)
                    state = m.PlantGearCmd.decode(got)[1].payload.gear_state if status == Status.OK else None
                    track.append((plant.syncs, model.landing_gear, model.gear_down, state))

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        airframe = subprocess.Popen([os.environ["FMOFP_AIRFRAME"], "--port-base", str(PORT_BASE), "--quiet"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        time.sleep(0.5)
        rts = [str(x) for rt in (27, AFR_RT) for x in ("--rt", rt)]
        bc = subprocess.Popen([os.environ["FMOFP_BC"], *rts, "--port-base", str(PORT_BASE), "--frames", str(FRAMES),
                               "--timeout-ms", "20", "--script", script],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        try:
            output, _ = bc.communicate(timeout=300)
        finally:
            stop.set()
            thread.join(timeout=2)
            airframe.kill()
            airframe.wait(timeout=10)
            airframe.stdout.close()
            plant.shutdown()
        self.assertEqual(0, bc.returncode, output)

        positions = [t[1] for t in track]
        self.assertEqual("up", positions[0])
        self.assertIn("transit", positions)
        self.assertEqual("down", positions[-1])
        moving = [t for t in track if t[1] == "transit"]
        self.assertGreater(moving[-1][0] - moving[0][0], 300, "about eight seconds of travel")
        self.assertEqual(GearState.DEPLOYED, track[-1][3])
        self.assertEqual(GearPosition.DOWN, model.sensors().gear)


if __name__ == "__main__":
    unittest.main()
