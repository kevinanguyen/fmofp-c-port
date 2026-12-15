"""The autopilot follows the flight plan (ICD v1.35): the mission, navigation, flight management and flight control
computers against the plant's flight dynamics, over the bus. Needs FMOFP_BC, FMOFP_FCS, FMOFP_NAV, FMOFP_FMS and
FMOFP_MISSION (CI sets them).

Two waypoints: one ahead, then one well off to the right of it and higher. The first is passed, the aircraft turns for
the second and climbs to it, and at the end of the route it holds what it has.
"""

import math
import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import MissionCommand, WaypointType
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(50950)
FCS_RT, MSN_RT, NAV_RT, FMS_RT = 5, 6, 7, 12
FRAMES = 11500           # just under four minutes of flight
ENGAGE_FRAME = 250       # the navigation solution and the route are in by then
NM_PER_DEG = 60.04


def offset(latitude, longitude, bearing_deg, distance_nm):
    """A point `distance_nm` from here on `bearing_deg` (flat: a few miles by the equator)."""
    b = math.radians(bearing_deg)
    return (latitude + distance_nm * math.cos(b) / NM_PER_DEG,
            longitude + distance_nm * math.sin(b) / NM_PER_DEG / math.cos(math.radians(latitude)))


def distance_nm(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0]))) * NM_PER_DEG


@needs("FMOFP_BC", "FMOFP_FCS", "FMOFP_NAV", "FMOFP_FMS", "FMOFP_MISSION")
class RouteFliesTest(unittest.TestCase):
    def test_the_waypoints_are_flown_in_turn_and_the_end_is_held(self):
        model = PlantModel(seed=7, dynamics=True)
        start = (model.latitude, model.longitude)
        heading, altitude = model.heading, round(model.altitude)
        first = offset(*start, heading, 6.0)
        second = offset(*first, heading + 90.0, 12.0)
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_route_"), "commands.txt")
        commands = [
            (100, MSN_RT, m.MsnCmd(cmd_seq=201, command=MissionCommand.ADD_WAYPOINT, waypoint_type=WaypointType.NAV,
                                   fly_over=True, latitude=first[0], longitude=first[1], altitude=float(altitude))),
            (110, MSN_RT, m.MsnCmd(cmd_seq=202, command=MissionCommand.ADD_WAYPOINT, waypoint_type=WaypointType.NAV,
                                   fly_over=True, latitude=second[0], longitude=second[1],
                                   altitude=float(altitude + 1000))),
            (ENGAGE_FRAME, FMS_RT, m.FmsNavUpdateCmd(cmd_seq=203, route=True)),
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
                    track.append((plant.syncs, model.latitude, model.longitude, model.altitude, model.heading))

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        partitions = [subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
                      for name in ("FMOFP_FCS", "FMOFP_NAV", "FMOFP_FMS", "FMOFP_MISSION")]
        time.sleep(0.5)
        rts = [str(x) for rt in (27, FCS_RT, MSN_RT, NAV_RT, FMS_RT) for x in ("--rt", rt)]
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

        flown = [t for t in track if t[0] >= ENGAGE_FRAME]
        self.assertTrue(flown)
        near_first = min(flown, key=lambda t: distance_nm((t[1], t[2]), first))
        near_second = min(flown, key=lambda t: distance_nm((t[1], t[2]), second))
        self.assertLess(distance_nm((near_first[1], near_first[2]), first), 1.0, "the first waypoint")
        self.assertLess(distance_nm((near_second[1], near_second[2]), second), 2.0, "the second waypoint")
        self.assertGreater(near_second[0], near_first[0], "in the route's order")
        self.assertAlmostEqual(altitude + 1000, near_second[3], delta=200.0, msg="climbed to the second's altitude")
        # The route ends at the second waypoint: the heading and altitude in force are held.
        after = [t for t in flown if t[0] > near_second[0] + 500]
        self.assertGreater(len(after), 200, "the flight goes on past the end of the route")
        headings = [(t[4] - after[0][4] + 180.0) % 360.0 - 180.0 for t in after]
        self.assertLess(max(headings) - min(headings), 10.0, "the last heading is held")
        self.assertAlmostEqual(altitude + 1000, after[-1][3], delta=150.0)


if __name__ == "__main__":
    unittest.main()
