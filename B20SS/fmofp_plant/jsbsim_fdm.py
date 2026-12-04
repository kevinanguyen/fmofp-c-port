"""The aircraft the plant flies with --fdm jsbsim (flight simulator unit FS1, FLIGHT_SIM.md).

JSBSim (https://github.com/JSBSim-Team/jsbsim, LGPL, `py -m pip install -r requirements-flightsim.txt`) flies a
six-degree-of-freedom aircraft: aerodynamics, engines, mass, atmosphere and the Earth. Until the B20SS flying-wing
model exists (FS4) the aircraft is JSBSim's stock B747: four engines and a 211.5 ft span, the nearest stock
aircraft to a B-2. It is world, the aircraft, so it lives in the plant, beside unit 36's `--dynamics` and the
random walk, and reads the same input: the flight control computer's commanded deflections, FCS_SURFACE_STATUS
relayed as PLANT_FCS_SURFACES (percent of travel; ailerons + roll right, elevator + nose up, rudder + nose right).

JSBSim's own signs differ on two axes, measured on the B747 (test_plant_jsbsim): a positive `elevator-cmd-norm`
pitches the nose down and a positive `rudder-cmd-norm` yaws it left, so the plant hands JSBSim minus the FCS's
elevator and rudder. A positive aileron rolls right in both.

The aircraft starts airborne and trimmed (JSBSim's steady-level trim sets the pitch trim and the throttles), so
neutral commands fly straight and level until the fly-by-wire laws exist (FS2); the plant's engines start at the
trimmed thrust. The engines: the plant's two (fmofp_plant.engine, at the engine computer's thrust) drive the B747's
four throttles in pairs, engine 1 the two left, engine 2 the two right, a thrust of N % a throttle at N % (the
B747 trims at about 51 % at 10,000 ft and 250 kt with the gear up; the demo's engine computer commands 58 %, so
there it gains speed: measured 2026-12-03).

JSBSim's ground is flat at the plant's terrain elevation under the start point until real terrain (FS5).
"""

import math

from fmofp_bus.icd.enums import Ssm
from fmofp_plant.terrain import M_PER_FT, local_metres

AIRCRAFT = "B747"
JSBSIM_DT = 0.01          # s; the plant steps JSBSim twice a 50 Hz frame
START_SPEED_KT = 250.0    # calibrated, at the start (the 250 kt below 10,000 ft rule, and a trimmable B747)
TINKER_LATITUDE = 35.4147   # Tinker AFB, Oklahoma (the flight simulator's start, FLIGHT_SIM.md)
TINKER_LONGITUDE = -97.3866
THROTTLES_PER_ENGINE = 2


def available():
    """True when the jsbsim package can be imported."""
    try:
        import jsbsim  # noqa: F401
    except ImportError:
        return False
    return True


class JsbsimFlight:
    """One JSBSim aircraft, trimmed at the model's starting state, flown from the FCS's commanded deflections."""

    def __init__(self, model, aircraft=AIRCRAFT):
        import jsbsim
        jsbsim.FGJSBBase().debug_lvl = 0  # no start-up banner on the plant's console
        fdm = jsbsim.FGFDMExec(None)
        fdm.set_debug_level(0)
        if not fdm.load_model(aircraft):
            raise RuntimeError(f"JSBSim could not load the aircraft {aircraft!r}")
        fdm.set_dt(JSBSIM_DT)
        self.ground_ft = model.terrain.elevation(*local_metres(model.latitude, model.longitude)) / M_PER_FT
        initial = {"ic/lat-geod-deg": model.latitude, "ic/long-gc-deg": model.longitude,
                   "ic/h-sl-ft": model.altitude, "ic/vc-kts": model.speed, "ic/psi-true-deg": model.heading,
                   "ic/terrain-elevation-ft": self.ground_ft, "ic/gamma-deg": 0.0}
        for name, value in initial.items():
            fdm[name] = value
        if not fdm.run_ic():
            raise RuntimeError("JSBSim refused the initial conditions")
        for i in range(len(model.engines.engines) * THROTTLES_PER_ENGINE):
            fdm[f"propulsion/engine[{i}]/set-running"] = 1
        fdm["gear/gear-cmd-norm"] = 0.0
        try:
            fdm.do_trim(1)  # steady level flight
        except Exception as error:  # jsbsim.TrimFailureError; the class is not importable by name in every version
            raise RuntimeError(f"JSBSim could not trim the {aircraft} at {model.altitude:.0f} ft, "
                               f"{model.speed:.0f} kt: {error}") from error
        self.fdm = fdm
        self.trim_throttles = [fdm[f"fcs/throttle-cmd-norm[{i}]"] for i in range(len(model.engines.engines)
                                                                                   * THROTTLES_PER_ENGINE)]
        for engine, i in zip(model.engines.engines, range(0, len(self.trim_throttles), THROTTLES_PER_ENGINE)):
            engine.thrust = 100.0 * sum(self.trim_throttles[i:i + THROTTLES_PER_ENGINE]) / THROTTLES_PER_ENGINE
        self.inputs = {"aileron": 0.0, "elevator": 0.0, "rudder": 0.0}
        self.commands = 0
        self.steps = 0
        self.publish(model)

    def command(self, surfaces):
        """A PLANT_FCS_SURFACES payload: percent of travel to JSBSim's -1..1 commands, in JSBSim's signs; a surface
        the flight control computer does not vouch for at neutral."""
        def share(value, ssm):
            return max(-1.0, min(1.0, value / 100.0)) if ssm == Ssm.NORMAL else 0.0
        self.inputs = {"aileron": share(surfaces.ailerons, surfaces.ailerons_ssm),
                       "elevator": -share(surfaces.elevator, surfaces.elevator_ssm),  # JSBSim: + is nose down
                       "rudder": -share(surfaces.rudder, surfaces.rudder_ssm)}        # JSBSim: + is nose left
        self.commands += 1

    def throttles(self, thrusts):
        """The four throttle settings for the plant's engines' thrusts (percent)."""
        return [max(0.0, min(1.0, thrust / 100.0)) for thrust in thrusts for _ in range(THROTTLES_PER_ENGINE)]

    def step(self, model, dt, thrusts):
        """Flies the aircraft for dt seconds and writes its state into the model."""
        fdm = self.fdm
        fdm["fcs/aileron-cmd-norm"] = self.inputs["aileron"]
        fdm["fcs/elevator-cmd-norm"] = self.inputs["elevator"]
        fdm["fcs/rudder-cmd-norm"] = self.inputs["rudder"]
        for i, setting in enumerate(self.throttles(thrusts)):
            fdm[f"fcs/throttle-cmd-norm[{i}]"] = setting
        for _ in range(max(1, int(round(dt / JSBSIM_DT)))):
            fdm.run()
            self.steps += 1
        self.publish(model)

    def publish(self, model):
        """The aircraft's state as the plant's flight state (what PLANT_SENSORS and PLANT_GPS carry)."""
        fdm = self.fdm
        model.altitude = max(0.0, fdm["position/h-sl-ft"])
        model.speed = max(0.0, fdm["velocities/vc-kts"])
        model.heading = fdm["attitude/psi-deg"] % 360.0
        model.pitch = fdm["attitude/theta-deg"]
        model.roll = fdm["attitude/phi-deg"]
        model.vertical_speed = fdm["velocities/h-dot-fps"] * 60.0
        model.angle_of_attack = fdm["aero/alpha-deg"]
        model.g_force = fdm["accelerations/Nz"]
        model.latitude = fdm["position/lat-geod-deg"]
        model.longitude = (fdm["position/long-gc-deg"] + 180.0) % 360.0 - 180.0

    def rates(self):
        """The body rates (deg/s: roll right, nose up, nose right positive) and the sideslip (deg, the wind from the
        right positive), as the rate gyros and the sideslip vane would measure them (PLANT_RATES)."""
        fdm = self.fdm
        return (math.degrees(fdm["velocities/p-rad_sec"]), math.degrees(fdm["velocities/q-rad_sec"]),
                math.degrees(fdm["velocities/r-rad_sec"]), fdm["aero/beta-deg"])

    def height_above_ground_ft(self):
        return self.fdm["position/h-agl-ft"]

    def track_deg(self):
        """The ground track (degrees true), for checks against the heading."""
        return math.degrees(math.atan2(self.fdm["velocities/v-east-fps"], self.fdm["velocities/v-north-fps"])) % 360
