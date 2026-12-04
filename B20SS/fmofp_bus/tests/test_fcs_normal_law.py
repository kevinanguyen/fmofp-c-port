"""Flight simulator unit FS2b: the flight control computer's fly-by-wire NORMAL law flying the JSBSim aircraft.

The real C++ law (fmofp_fcs_tool, the partition's logic stepped one frame a line) and the plant's JSBSim aircraft in
lockstep at 50 Hz, faster than real time: hands off it holds its altitude; the stick commands pitch and roll rates and
the law holds the attitude it is let go at; a steep bank rolls back to 33 degrees; full aft stick stops at the pitch,
angle of attack and load factor limits; and an engine out is trimmed away by the rudder, where DIRECT, hands off,
spirals. Needs the jsbsim package and FMOFP_FCS_TOOL; skipped without them.
"""

import logging
import os
import subprocess
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import FcsLaw, Ssm
from fmofp_bus.tests._support import binary_env, needs
from fmofp_plant import jsbsim_fdm as j
from fmofp_plant.plant import PlantModel

FRAME_S = 0.02
QUIET = dict(weather=False, traffic=False, ground=False, rf=False, esm=False, scan_sensors=False, electrical=False,
             utilities=False)


class Loop:
    """The JSBSim aircraft and the flight control computer's laws, one frame at a time."""

    def __init__(self):
        logging.disable(logging.CRITICAL)
        self.model = PlantModel(seed=1, fdm="jsbsim", latitude=j.TINKER_LATITUDE, longitude=j.TINKER_LONGITUDE,
                                **QUIET)
        self.tool = subprocess.Popen([os.environ["FMOFP_FCS_TOOL"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, env=binary_env())
        self.log = []

    def frame(self, law=FcsLaw.NORMAL, pitch=0.0, roll=0.0, pedals=0.0):
        md = self.model
        r = md.rates()
        self.tool.stdin.write(f"frame {md.pitch} {md.roll} {md.heading} {md.speed} {md.altitude} "
                              f"{md.angle_of_attack} {md.g_force} {md.vertical_speed} {r.roll_rate} {r.pitch_rate} "
                              f"{r.yaw_rate} {r.sideslip} {int(law)} {pitch} {roll} {pedals}\n")
        self.tool.stdin.flush()
        out = self.tool.stdout.readline().split()
        flown, ailerons, elevator, rudder = int(out[0]), float(out[1]), float(out[2]), float(out[3])
        md.jsbsim.command(m.FcsSurfaceStatus(ailerons_ssm=Ssm.NORMAL, elevator_ssm=Ssm.NORMAL, rudder_ssm=Ssm.NORMAL,
                                             ailerons=ailerons, elevator=elevator, rudder=rudder))
        md.fly(FRAME_S)
        state = dict(law=flown, rudder=rudder, pitch=md.pitch, roll=md.roll, heading=md.heading, alt=md.altitude,
                     aoa=md.angle_of_attack, nz=md.g_force, beta=r.sideslip)
        self.log.append(state)
        return state

    def run(self, seconds, **stick):
        state = None
        for _ in range(int(round(seconds / FRAME_S))):
            state = self.frame(**stick)
        return state

    def close(self):
        self.tool.stdin.close()
        self.tool.wait(timeout=10)
        self.tool.stdout.close()
        logging.disable(logging.NOTSET)


def heading_error(heading):
    return min(heading, 360.0 - heading)


@unittest.skipUnless(j.available(), "the jsbsim package is not installed")
@needs("FMOFP_FCS_TOOL")
class NormalLawFliesTheJsbsimAircraftTest(unittest.TestCase):
    def setUp(self):
        self.loop = Loop()
        self.addCleanup(self.loop.close)

    def test_hands_off_it_holds_its_altitude_and_heading(self):
        start = self.loop.model.altitude
        state = self.loop.run(30.0)
        self.assertEqual(FcsLaw.NORMAL, state["law"])
        self.assertLess(max(abs(s["alt"] - start) for s in self.loop.log), 20.0)
        self.assertLess(heading_error(state["heading"]), 0.5)
        self.assertLess(abs(state["roll"]), 0.5)

    def test_aft_stick_raises_the_nose_and_the_law_holds_where_it_is_let_go(self):
        start = self.loop.model.pitch
        self.loop.run(2.0, pitch=50.0)
        released = self.loop.run(0.5)["pitch"]
        self.assertGreater(released, start + 2.5, "50 % aft, 2.5 deg/s, for two seconds")
        later = self.loop.run(10.0)["pitch"]
        self.assertAlmostEqual(released, later, delta=1.0)
        self.loop.run(2.0, pitch=-50.0)
        self.assertLess(self.loop.run(0.5)["pitch"], later - 2.5)

    def test_roll_stick_banks_it_and_the_law_holds_the_bank(self):
        self.loop.run(2.0, roll=50.0)
        held = self.loop.run(2.0)["roll"]
        self.assertGreater(held, 6.0, "right stick, right bank")
        self.assertAlmostEqual(held, self.loop.run(20.0)["roll"], delta=2.5)
        self.loop.run(3.0, roll=-60.0)
        self.assertLess(self.loop.run(1.0)["roll"], -5.0)

    def test_a_steep_bank_let_go_rolls_back_to_thirty_three_degrees(self):
        self.loop.run(4.0, roll=80.0)
        self.assertGreater(self.loop.log[-1]["roll"], 36.0)
        self.assertAlmostEqual(33.0, self.loop.run(15.0)["roll"], delta=2.0)
        self.assertLess(max(s["roll"] for s in self.loop.log), 60.0)

    def test_full_aft_stick_is_held_to_the_protections(self):
        self.loop.run(15.0, pitch=100.0)
        log = self.loop.log
        self.assertLess(max(s["pitch"] for s in log), 31.5, "pitch_max 30")
        self.assertLess(max(s["aoa"] for s in log), 13.5, "aoa_max 12")
        self.assertLess(max(s["nz"] for s in log), 2.6, "nz_max 2.5")
        self.assertGreater(max(s["pitch"] for s in log), 20.0, "but it did pull")

    def test_an_engine_out_is_trimmed_away_where_direct_spirals(self):
        self.loop.run(5.0)
        self.loop.model.engines.engines[1].thrust = 20.0
        state = self.loop.run(35.0)
        self.assertLess(max(abs(s["roll"]) for s in self.loop.log), 2.0)
        self.assertLess(heading_error(state["heading"]), 3.0)
        self.assertLess(abs(state["beta"]), 0.5, "the sideslip trimmed out")
        self.assertLess(state["rudder"], -3.0, "left rudder holds the right engine's yaw")

        direct = Loop()
        try:
            direct.run(5.0, law=FcsLaw.DIRECT)
            direct.model.engines.engines[1].thrust = 20.0
            spiral = direct.run(35.0, law=FcsLaw.DIRECT)
        finally:
            direct.close()
        self.assertEqual(FcsLaw.DIRECT, spiral["law"])
        self.assertGreater(max(abs(s["roll"]) for s in direct.log), 15.0, "DIRECT, hands off: the spiral")


if __name__ == "__main__":
    unittest.main()
