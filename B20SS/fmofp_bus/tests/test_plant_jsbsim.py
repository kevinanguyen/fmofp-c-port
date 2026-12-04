"""Flight simulator unit FS1: the plant's JSBSim aircraft (fmofp_plant.jsbsim_fdm, --fdm jsbsim).

The aircraft starts trimmed over Tinker AFB and flies straight and level hands off; each FCS surface command moves
it the way FCS_SURFACE_STATUS's signs say; the engines' thrust drives its throttles; it owns the position; the walk
and unit 36's dynamics are unchanged; and on the bus the real flight control computer's command pitches it up
(needs FMOFP_BC and FMOFP_FCS). Every test here needs the jsbsim package (requirements-flightsim.txt) and is
skipped without it, so the gate does not depend on it.
"""

import os
import subprocess
import tempfile
import threading
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import ControlSurface, Ssm
from fmofp_bus.status import Status
from fmofp_bus.tests._support import binary_env, free_port_base, needs
from fmofp_plant import jsbsim_fdm as j
from fmofp_plant.plant import PlantModel, PlantTerminal, SYNC_HZ

PORT_BASE = free_port_base(64750)
FCS_RT = m.FcsSurfaceStatus.RT
FRAME_S = 1.0 / SYNC_HZ

needs_jsbsim = unittest.skipUnless(j.available(), "the jsbsim package is not installed "
                                                  "(py -m pip install -r requirements-flightsim.txt)")


def surfaces(ailerons=0.0, elevator=0.0, rudder=0.0, ssm=Ssm.NORMAL):
    return m.FcsSurfaceStatus(ailerons_ssm=ssm, elevator_ssm=ssm, rudder_ssm=ssm, ailerons=ailerons,
                              elevator=elevator, rudder=rudder)


def quiet_model(**kwargs):
    return PlantModel(seed=5, weather=False, traffic=False, ground=False, rf=False, esm=False, scan_sensors=False,
                      electrical=False, utilities=False, fdm="jsbsim", latitude=j.TINKER_LATITUDE,
                      longitude=j.TINKER_LONGITUDE, **kwargs)


def fly(model, seconds):
    """Flies the model as the plant terminal does: a JSBSim step every frame, the world at 10 Hz."""
    for frame in range(int(round(seconds * SYNC_HZ))):
        model.fly(FRAME_S)
        if frame % 5 == 4:
            model.move(0.1)


@needs_jsbsim
class TrimmedStartTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = quiet_model()
        cls.start = (cls.model.latitude, cls.model.longitude)
        fly(cls.model, 60.0)

    def test_it_starts_over_tinker_at_ten_thousand_feet_and_250_knots(self):
        model = quiet_model()
        self.assertAlmostEqual(j.TINKER_LATITUDE, model.latitude, places=4)
        self.assertAlmostEqual(j.TINKER_LONGITUDE, model.longitude, places=4)
        self.assertAlmostEqual(10000.0, model.altitude, delta=1.0)
        self.assertAlmostEqual(250.0, model.speed, delta=0.5)
        self.assertAlmostEqual(1.0, model.g_force, delta=0.01)
        self.assertGreater(model.jsbsim.height_above_ground_ft(), 3000.0, "above the plant's hills")

    def test_hands_off_it_flies_straight_and_level_for_a_minute(self):
        model = self.model
        self.assertAlmostEqual(10000.0, model.altitude, delta=50.0)
        self.assertAlmostEqual(250.0, model.speed, delta=3.0)
        self.assertLess(abs(model.roll), 1.0)
        self.assertLess(min(model.heading, 360.0 - model.heading), 1.0)
        self.assertLess(abs(model.vertical_speed), 200.0)

    def test_it_owns_the_position_and_moves_north_at_its_true_airspeed(self):
        # 250 kt calibrated at 10,000 ft is about 290 kt true: 4.8 nm, 0.08 deg of latitude, a minute
        moved = self.model.latitude - self.start[0]
        self.assertAlmostEqual(0.080, moved, delta=0.006)
        self.assertAlmostEqual(self.start[1], self.model.longitude, delta=0.002)
        self.assertEqual(6000, self.model.jsbsim.steps, "two JSBSim steps a 50 Hz frame, 3000 frames")


@needs_jsbsim
class SurfaceCommandTest(unittest.TestCase):
    def test_elevator_nose_up_pitches_the_nose_up_and_climbs(self):
        model = quiet_model()
        pitch, altitude = model.pitch, model.altitude
        model.jsbsim.command(surfaces(elevator=20.0))
        fly(model, 2.0)
        self.assertGreater(model.pitch, pitch + 2.0)
        self.assertGreater(model.vertical_speed, 500.0)
        model.jsbsim.command(surfaces())
        fly(model, 3.0)
        self.assertGreater(model.altitude, altitude + 50.0)

    def test_elevator_nose_down_pitches_the_nose_down(self):
        model = quiet_model()
        pitch = model.pitch
        model.jsbsim.command(surfaces(elevator=-20.0))
        fly(model, 2.0)
        self.assertLess(model.pitch, pitch - 2.0)
        self.assertLess(model.vertical_speed, -500.0)

    def test_ailerons_right_roll_right_and_the_aircraft_turns_right(self):
        model = quiet_model()
        model.jsbsim.command(surfaces(ailerons=20.0))
        fly(model, 2.0)
        self.assertGreater(model.roll, 3.0)
        model.jsbsim.command(surfaces())
        fly(model, 5.0)
        self.assertGreater(model.heading, 0.5)
        self.assertLess(model.heading, 180.0, "a right turn from north")

    def test_ailerons_left_roll_left(self):
        model = quiet_model()
        model.jsbsim.command(surfaces(ailerons=-20.0))
        fly(model, 2.0)
        self.assertLess(model.roll, -3.0)

    def test_rudder_right_yaws_the_nose_right(self):
        model = quiet_model()
        model.jsbsim.command(surfaces(rudder=30.0))
        fly(model, 1.0)
        self.assertGreater(model.heading, 0.2)
        self.assertLess(model.heading, 180.0)

    def test_unvouched_surfaces_are_neutral(self):
        model = quiet_model()
        model.jsbsim.command(surfaces(ailerons=100.0, elevator=100.0, rudder=100.0, ssm=Ssm.NO_COMPUTED_DATA))
        self.assertEqual({"aileron": 0.0, "elevator": 0.0, "rudder": 0.0}, model.jsbsim.inputs)

    def test_the_relayed_message_is_taken_in_jsbsims_signs(self):
        model = quiet_model()
        status, words = m.PlantFcsSurfaces(payload=surfaces(ailerons=25.0, elevator=-40.0, rudder=10.0)).encode()
        self.assertEqual(Status.OK, status)
        self.assertTrue(model.surface_command(words))
        self.assertEqual({"aileron": 0.25, "elevator": 0.4, "rudder": -0.1}, model.jsbsim.inputs)


@needs_jsbsim
class EngineTest(unittest.TestCase):
    def test_the_engines_start_at_the_trimmed_thrust(self):
        model = quiet_model()
        flight = model.jsbsim
        self.assertEqual(4, len(flight.trim_throttles))
        for engine in model.engines.engines:
            self.assertAlmostEqual(100.0 * flight.trim_throttles[0], engine.thrust, places=6)
        self.assertAlmostEqual(51.0, model.engines.engines[0].thrust, delta=3.0, msg="the B747's trim, gear up")

    def test_the_two_engines_drive_the_four_throttles_in_pairs(self):
        flight = quiet_model().jsbsim
        self.assertEqual([0.7, 0.7, 0.4, 0.4], flight.throttles([70.0, 40.0]))
        self.assertEqual([0.0, 0.0, 1.0, 1.0], flight.throttles([-5.0, 120.0]))

    def test_more_thrust_speeds_the_aircraft_up(self):
        model = quiet_model()
        for engine in model.engines.engines:
            engine.thrust += 25.0
        fly(model, 20.0)
        self.assertGreater(model.speed, 255.0)


@needs_jsbsim
class FlightModelChoiceTest(unittest.TestCase):
    def test_the_walk_and_unit_36_are_unchanged(self):
        walked = PlantModel(seed=9, weather=False, traffic=False, ground=False)
        chosen = PlantModel(seed=9, weather=False, traffic=False, ground=False, fdm="walk")
        for _ in range(50):
            walked.fly(0.1)
            chosen.fly(0.1)
        self.assertEqual((walked.altitude, walked.speed, walked.heading), (chosen.altitude, chosen.speed,
                                                                           chosen.heading))
        self.assertIsNone(chosen.jsbsim)
        self.assertFalse(chosen.step_every_frame)
        self.assertEqual("dynamics", PlantModel(seed=9, dynamics=True).fdm)
        self.assertIsNotNone(PlantModel(seed=9, fdm="dynamics").dynamics)

    def test_an_unknown_flight_model_is_refused(self):
        with self.assertRaises(ValueError):
            PlantModel(seed=9, fdm="xplane")


@needs_jsbsim
@needs("FMOFP_BC", "FMOFP_FCS")
class FcsFliesJsbsimTest(unittest.TestCase):
    def test_a_surface_command_pitches_the_jsbsim_aircraft_up(self):
        script = os.path.join(tempfile.mkdtemp(prefix="fmofp_jsbsim_"), "commands.txt")
        lines = []
        for frame, seq, position in ((60, 201, 20.0), (110, 202, 0.0)):
            status, words = m.FcsSurfaceCmd(cmd_seq=seq, surface=ControlSurface.ELEVATOR, position=position).encode()
            self.assertEqual(Status.OK, status)
            lines.append(f"{frame} {FCS_RT} {m.FcsSurfaceCmd.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words))
        with open(script, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        model = quiet_model()
        start_pitch = model.pitch
        plant = PlantTerminal(model, PORT_BASE)
        self.assertEqual(Status.OK, plant.init(), "plant port in use?")
        stop = threading.Event()
        samples = []

        def pump():
            while not stop.is_set():
                if plant.poll(0.005):
                    samples.append((plant.syncs, model.pitch, model.altitude))

        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        fcs = subprocess.Popen([os.environ["FMOFP_FCS"], "--port-base", str(PORT_BASE), "--quiet"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        time.sleep(0.3)
        bc = subprocess.Popen([os.environ["FMOFP_BC"], "--rt", "27", "--rt", str(FCS_RT), "--port-base",
                               str(PORT_BASE), "--frames", "250", "--timeout-ms", "20", "--script", script],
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
        self.assertEqual(0, bc.returncode, output)
        self.assertGreater(plant.surface_commands, 10, "FCS_SURFACE_STATUS reached the plant at 10 Hz")
        self.assertEqual(2 * plant.syncs, model.jsbsim.steps, "JSBSim stepped every frame")
        before = [p for f, p, _ in samples if f < 60]
        peak = max(p for f, p, _ in samples if 60 <= f < 150)
        self.assertTrue(before)
        self.assertLess(max(abs(p - start_pitch) for p in before), 0.2, "no command, trimmed flight")
        self.assertGreater(peak, start_pitch + 2.0, "20 % nose up for a second pitched the aircraft up")
        self.assertGreater(max(a for _, _, a in samples), 10020.0, "and it climbed")


if __name__ == "__main__":
    unittest.main()
