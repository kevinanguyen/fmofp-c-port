"""The navigation display's compass rose over the real bus (ICD v1.30).

The plant holds the heading at 90 degrees; the flight management partition (RT 12) computes the rose from the sensed
heading it is relayed (FMS_SENSORS) and carries it in FMS_FLIGHT_DATA: north lies 270 degrees clockwise from the
nose, east dead ahead, south at 90, west at 180. (A rose withdrawn with a stale or invalid heading is the unit
tests' part: the plant always vouches for its heading.)
"""

import os
import subprocess
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import Ssm
from fmofp_bus.monitor import Monitor
from fmofp_bus.status import Status
from fmofp_bus.tests._support import STRICT, binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(60250)
FRAMES = 120
SYNC_MODE_CODE = 17
HOLD = dict(speed=450.0, heading=90.0, altitude=30000.0, vertical_speed=0.0, pitch=0.0, roll=0.0,
            angle_of_attack=2.0, g_force=1.0)
LSB = 360.0 / 65536


class PlantThread(threading.Thread):
    def __init__(self, plant):
        super().__init__(daemon=True)
        self.plant = plant
        self.stop = threading.Event()

    def run(self):
        while not self.stop.is_set():
            self.plant.poll(0.002)


@needs("FMOFP_BC", "FMOFP_FMS")
class CompassRoseEndToEndTest(unittest.TestCase):
    processes = []
    plant_thread = None
    plant = None
    monitor = None

    @classmethod
    def setUpClass(cls):
        try:
            cls.model = PlantModel(seed=9)
            cls.model.hold = dict(HOLD)
            cls.plant = PlantTerminal(cls.model, PORT_BASE)
            assert cls.plant.init() == Status.OK, "plant port in use?"
            cls.plant_thread = PlantThread(cls.plant)
            cls.plant_thread.start()
            cls.monitor = Monitor(PORT_BASE)
            assert cls.monitor.open() == Status.OK, "monitor port in use?"
            cls.processes.append(subprocess.Popen(
                [os.environ["FMOFP_FMS"], "--port-base", str(PORT_BASE), "--quiet"], stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, env=binary_env()))
            time.sleep(0.3)
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for p in cls.processes:
            p.kill()
            p.wait(timeout=10)
            p.stdout.close()
        cls.processes = []
        if cls.plant_thread is not None:
            cls.plant_thread.stop.set()
            cls.plant_thread.join(timeout=2)
        if cls.plant is not None:
            cls.plant.shutdown()
        if cls.monitor is not None:
            cls.monitor.close()

    def flight_data(self):
        """The FMS_FLIGHT_DATA of the last 20 frames of a free run of the plant and the FMS."""
        self.monitor.drain()
        bc = subprocess.Popen(
            [os.environ["FMOFP_BC"], "--rt", "27", "--rt", "12", "--port-base", str(PORT_BASE), "--frames",
             str(FRAMES), "--free-run", *STRICT, "--timeout-ms", "20"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        records = self.monitor.read_until(lambda: bc.poll() is not None)
        output = bc.stdout.read()
        bc.stdout.close()
        self.assertEqual(0, bc.wait(timeout=60), output)
        frame, found = -1, []
        for record in records:
            cw = record.command
            if cw.is_mode_code and cw.count_or_mode == SYNC_MODE_CODE:
                frame += 1
            elif (frame >= FRAMES - 20 and cw.transmit and not cw.is_mode_code and cw.rt == m.FmsFlightData.RT
                  and cw.subaddress == m.FmsFlightData.SUBADDRESS and record.answered):
                status, msg = m.FmsFlightData.decode(record.received)
                self.assertEqual(Status.OK, status)
                found.append(msg)
        self.assertTrue(found, "no FMS_FLIGHT_DATA in the last 20 frames")
        return found[-1]

    def test_the_rose_turns_with_the_held_heading_and_goes_with_it(self):
        d = self.flight_data()
        self.assertEqual(Ssm.NORMAL, d.heading_ssm)
        self.assertAlmostEqual(90.0, d.heading, delta=LSB)
        self.assertEqual(Ssm.NORMAL, d.rose_ssm)
        for name, expected in (("rose_north", 270.0), ("rose_east", 0.0), ("rose_south", 90.0), ("rose_west", 180.0)):
            got = getattr(d, name)
            self.assertAlmostEqual(0.0, (got - expected + 180.0) % 360.0 - 180.0, delta=LSB, msg=name)


if __name__ == "__main__":
    unittest.main()
