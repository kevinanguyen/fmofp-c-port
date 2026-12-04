"""Flight simulator unit FS2a (ICD v1.30): the pilot station (RT 29), the plant's rate gyros (PLANT_RATES) and the
flight control computer's laws.

The pilot station's controls and script; each flight model's body rates; and over the bus (needs FMOFP_BC and
FMOFP_FCS) the station asking the real flight control computer for its DIRECT law, the computer flying the plant's
surfaces from the stick at 50 Hz, then the SURFACE law and neutral surfaces again once the stick is let go.
"""

import os
import subprocess
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import FcsLaw, Ssm
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_pilot.station import Controls, PilotTerminal, parse_script
from fmofp_plant import jsbsim_fdm
from fmofp_plant.plant import PlantModel, PlantTerminal

PORT_BASE = free_port_base(62750)
QUIET = dict(weather=False, traffic=False, ground=False, rf=False, esm=False, scan_sensors=False, electrical=False,
             utilities=False)


class ControlsTest(unittest.TestCase):
    def test_hands_off_is_no_computed_data_and_the_surface_law(self):
        message = Controls().message()
        self.assertEqual(Ssm.NO_COMPUTED_DATA, message.inputs_ssm)
        self.assertEqual(FcsLaw.SURFACE, message.law_request)
        self.assertEqual(Status.OK, message.encode()[0])

    def test_set_is_vouched_for_and_clamped_to_full_travel(self):
        c = Controls()
        c.set("direct", 25.0, -150.0, 10.0)
        message = c.message()
        self.assertEqual((Ssm.NORMAL, FcsLaw.DIRECT, 25.0, -100.0, 10.0),
                         (message.inputs_ssm, message.law_request, message.stick_pitch, message.stick_roll,
                          message.pedals))
        status, words = message.encode()
        self.assertEqual(Status.OK, status)
        status, back = m.PilotInput.decode(words)
        self.assertEqual((FcsLaw.DIRECT, -100.0), (back.law_request, back.stick_roll))
        c.release()
        self.assertEqual(Ssm.NO_COMPUTED_DATA, c.message().inputs_ssm)

    def test_the_script(self):
        events = parse_script("# a pull and a release\n1.5 direct 20 0 0\n\n0.5 NORMAL 0 -10 5  # first\n3 release\n")
        self.assertEqual([(25, ("set", FcsLaw.NORMAL, 0.0, -10.0, 5.0)), (75, ("set", FcsLaw.DIRECT, 20.0, 0.0, 0.0)),
                          (150, ("release",))], events)
        with self.assertRaises(ValueError):
            parse_script("1 sideways 0 0 0")
        with self.assertRaises(ValueError):
            parse_script("1 DIRECT 0 0")

    def test_the_terminal_applies_its_script_frame_by_frame(self):
        pilot = PilotTerminal(script=parse_script("0.04 DIRECT 10 0 0\n0.1 release"))
        seen = []
        for _ in range(6):
            pilot.apply_script()
            pilot.syncs += 1
            seen.append(pilot.controls.engaged)
        self.assertEqual([False, False, True, True, True, False], seen)


class PlantRatesTest(unittest.TestCase):
    def test_the_walk_has_no_rates(self):
        r = PlantModel(seed=1, **QUIET).rates()
        self.assertEqual({Ssm.NO_COMPUTED_DATA}, {r.roll_rate_ssm, r.pitch_rate_ssm, r.yaw_rate_ssm, r.sideslip_ssm})
        self.assertEqual(Status.OK, r.encode()[0])

    def test_unit_36s_dynamics_has_rates_but_no_sideslip(self):
        model = PlantModel(seed=1, dynamics=True, **QUIET)
        model.dynamics.command(m.FcsSurfaceStatus(ailerons_ssm=Ssm.NORMAL, elevator_ssm=Ssm.NORMAL,
                                                  rudder_ssm=Ssm.NORMAL, ailerons=20.0, elevator=10.0))
        for _ in range(5):
            model.fly(0.1)
        r = model.rates()
        self.assertEqual((Ssm.NORMAL, Ssm.NORMAL, Ssm.NORMAL, Ssm.NO_COMPUTED_DATA),
                         (r.roll_rate_ssm, r.pitch_rate_ssm, r.yaw_rate_ssm, r.sideslip_ssm))
        self.assertGreater(r.roll_rate, 5.0, "right aileron, rolling right")
        self.assertGreater(r.pitch_rate, 1.0, "nose up")
        self.assertGreater(r.yaw_rate, 0.0, "a right bank turns right")

    @unittest.skipUnless(jsbsim_fdm.available(), "the jsbsim package is not installed")
    def test_the_jsbsim_aircraft_measures_all_four(self):
        model = PlantModel(seed=1, fdm="jsbsim", latitude=jsbsim_fdm.TINKER_LATITUDE,
                           longitude=jsbsim_fdm.TINKER_LONGITUDE, **QUIET)
        r = model.rates()
        self.assertEqual({Ssm.NORMAL}, {r.roll_rate_ssm, r.pitch_rate_ssm, r.yaw_rate_ssm, r.sideslip_ssm})
        self.assertLess(max(abs(r.roll_rate), abs(r.pitch_rate), abs(r.yaw_rate), abs(r.sideslip)), 0.5, "trimmed")
        model.jsbsim.command(m.FcsSurfaceStatus(ailerons_ssm=Ssm.NORMAL, elevator_ssm=Ssm.NORMAL,
                                                rudder_ssm=Ssm.NORMAL, ailerons=20.0, elevator=20.0))
        for _ in range(25):
            model.fly(0.02)
        r = model.rates()
        self.assertGreater(r.roll_rate, 1.0, "rolling right")
        self.assertGreater(r.pitch_rate, 0.5, "pitching up")
        self.assertEqual(Status.OK, r.encode()[0])


@needs("FMOFP_BC", "FMOFP_FCS")
class PilotFliesThroughTheFcsTest(unittest.TestCase):
    def test_the_stick_flies_the_surfaces_under_direct_and_letting_go_returns_to_surface(self):
        # Frame 50: DIRECT, 20 % aft stick and 15 % right; frame 150: let go.
        pilot = PilotTerminal(port_base=PORT_BASE, script=parse_script("1 DIRECT 20 15 0\n3 release"))
        model = PlantModel(seed=3, dynamics=True, **QUIET)
        received = []
        take = model.surface_command

        def record(words):
            status, message = m.PlantFcsSurfaces.decode(words)
            if status == Status.OK:
                received.append((plant.syncs, message.payload.law, message.payload.elevator,
                                 message.payload.ailerons))
            return take(words)

        model.surface_command = record
        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        self.assertEqual(Status.OK, pilot.init(), "pilot port in use?")
        stop = threading.Event()

        def pump():
            while not stop.is_set():
                plant.poll(0.002)
                pilot.poll(0.002)

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        fcs = subprocess.Popen([os.environ["FMOFP_FCS"], "--port-base", str(PORT_BASE), "--quiet"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        time.sleep(0.3)
        bc = subprocess.Popen([os.environ["FMOFP_BC"], "--rt", "27", "--rt", "5", "--rt", "29", "--port-base",
                               str(PORT_BASE), "--frames", "250", "--timeout-ms", "20"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        try:
            output, _ = bc.communicate(timeout=60)
        finally:
            stop.set()
            thread.join(timeout=2)
            fcs.kill()
            fcs.wait(timeout=10)
            fcs.stdout.close()
            plant.shutdown()
            pilot.shutdown()
        self.assertEqual(0, bc.returncode, output)
        self.assertGreater(len(received), 200, "FCS_SURFACE_STATUS reaches the plant every frame (50 Hz)")
        before = [r for r in received if r[0] < 45]
        during = [r for r in received if 60 <= r[0] < 145]
        after = [r for r in received if r[0] >= 165]
        self.assertTrue(before and during and after)
        self.assertEqual({(FcsLaw.SURFACE, 0.0, 0.0)}, {r[1:] for r in before}, "hands off: the SURFACE law")
        self.assertEqual({(FcsLaw.DIRECT, 20.0, 15.0)}, {r[1:] for r in during}, "the stick, percent for percent")
        self.assertEqual({(FcsLaw.SURFACE, 0.0, 0.0)}, {r[1:] for r in after}, "let go: SURFACE, the stick's surfaces "
                                                                               "neutral")
        self.assertGreater(model.dynamics.commands, 200)


if __name__ == "__main__":
    unittest.main()
