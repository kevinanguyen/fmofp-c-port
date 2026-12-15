"""The flight surfaces in the loop (ICD v1.36): the flight control computer's commands move the surfaces, the plant
flies the surfaces' measured positions, a hands-off axis returns to level and the trim moves a surface. Needs
FMOFP_BC, FMOFP_FCS and FMOFP_SURFACES (CI sets them).
"""

import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import ControlSurface, SurfaceCommand, TrimAxis
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(51100)
FCS_RT, FSF_RT = 5, 21
FRAMES = 1800
PUSH, LET_GO, TRIM = 150, 400, 1100


@needs("FMOFP_BC", "FMOFP_FCS", "FMOFP_SURFACES")
class SurfacesLoopTest(unittest.TestCase):
    def test_the_aircraft_flies_the_surfaces_and_levels_when_let_go(self):
        model = PlantModel(seed=7, dynamics=True)
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_surfaces_loop_"), "commands.txt")
        commands = [
            (PUSH, FCS_RT, m.FcsSurfaceCmd(cmd_seq=201, surface=ControlSurface.AILERONS, position=5.0)),
            (PUSH + 5, FCS_RT, m.FcsSurfaceCmd(cmd_seq=202, surface=ControlSurface.ELEVATOR, position=5.0)),
            (LET_GO, FCS_RT, m.FcsSurfaceCmd(cmd_seq=203, surface=ControlSurface.AILERONS, position=0.0)),
            (LET_GO + 5, FCS_RT, m.FcsSurfaceCmd(cmd_seq=204, surface=ControlSurface.ELEVATOR, position=0.0)),
            (TRIM, FSF_RT, m.FsfCmd(cmd_seq=205, command=SurfaceCommand.SET_TRIM, axis=TrimAxis.PITCH, value=4.0)),
        ]
        with open(script, "w", encoding="utf-8") as f:
            for frame, rt, command in commands:
                status, words = command.encode()
                self.assertEqual(Status.OK, status)
                f.write(f"{frame} {rt} {command.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words) + "\n")

        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        stop = threading.Event()
        track = []

        def pump():
            while not stop.is_set():
                if plant.poll(0.005):
                    track.append((plant.syncs, model.roll, model.pitch, dict(model.dynamics.inputs),
                                  model.dynamics.measured))

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        partitions = [subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
                      for name in ("FMOFP_FCS", "FMOFP_SURFACES")]
        time.sleep(0.5)
        rts = [str(x) for rt in (27, FCS_RT, FSF_RT) for x in ("--rt", rt)]
        bc = subprocess.Popen([os.environ["FMOFP_BC"], *rts, "--port-base", str(PORT_BASE), "--frames", str(FRAMES),
                               "--timeout-ms", "20", "--script", script],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        try:
            output, _ = bc.communicate(timeout=300)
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
            out = [t for t in track if first <= t[0] < last]
            self.assertTrue(out, (first, last))
            return out

        self.assertTrue(between(100, PUSH)[-1][4], "the plant flies the measured surfaces")
        pushed = between(PUSH, LET_GO)
        self.assertGreater(max(t[1] for t in pushed), 10.0, "the ailerons' command banks the aircraft")
        self.assertGreater(max(t[2] for t in pushed), 8.0, "the elevator's command raises the nose")
        level = between(LET_GO + 500, TRIM)
        self.assertLess(max(abs(t[1]) for t in level), 1.0, "let go, the wings return to level")
        self.assertLess(max(abs(t[2]) for t in level), 1.0, "and so does the nose")
        trimmed = between(FRAMES - 200, FRAMES)
        for t in trimmed:
            self.assertAlmostEqual(5.0, t[2], delta=1.0, msg="4 degrees of nose-up trim: 4 / 0.8 of pitch")


if __name__ == "__main__":
    unittest.main()
