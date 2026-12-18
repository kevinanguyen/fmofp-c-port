# 10. Flight Management, Flight Control and the Aircraft

**Navigation:** [← Holographic Displays](09_Holographic_Display_System.md) | [Table of Contents](00_Title_and_TOC.md) | [The Bus →](11_Communication_Messaging.md)

---

This chapter covers the flight software outside the radars and displays, and the simulated aircraft it flies. Each
partition is a C++ program under `B20SS/ofp/partitions/<name>`, started by the demo or by hand
(`ofp/build/<preset>/partitions/fmofp_<name> --port-base 51000`). Its status message carries its state (INITIALIZING,
NORMAL, DEGRADED, ...); its commands are numbered. Every command below can be sent from the prompt with `send ID
field=value ...` (chapter 12); the named shortcuts are given where they exist.

## 10.1 The aircraft: the plant (RT 27)

The plant (`py -m fmofp_plant`, `B20SS/fmofp_plant`) is the world the flight software measures: the aircraft's flight
state, GPS pseudoranges, weather, terrain, traffic, the ground, radio fields, emitters, sensor scans, two engines, the
electrical system, the cabin, hydraulic pressures and airframe gauges. Each part has its own seeded random generator
(`--seed N` repeats a flight).

The aircraft's flight state is flown one of two ways:

- **Flight dynamics** (the normal aircraft, the default since ICD v1.37): upstream's `FlightDynamicsProcessor` driven by
  the flight control computer's commanded surface deflections (`FCS_SURFACE_STATUS`, relayed to the plant). Each
  axis' rate follows the command (roll 120, pitch 60, yaw 30 deg/s at full deflection) with a damping time constant;
  the attitude integrates the rates. The plant adds what the class left out: a banked aircraft turns (g tan(roll)/V),
  a pitched one climbs (V sin(pitch)), and the speed follows the engines' thrust (150 kt at idle plus 5 kt a percent).
  With no command it flies straight and level. It flies in a wind, 15 kt from the west with a slow drift
  (`--hold wind_speed=0` removes it), so the ground speed and track differ from the airspeed and heading.
- **The random walk** (`--walk`, of the plant or the demo): the original flight control
  computer's walk of altitude, speed, heading and attitude at 10 Hz.

The landing gear is the plant's too: `send FMS_CONTROL_CMD gear_present=1 gear=DOWN` (or `AFR_CMD`) moves it in eight
seconds, `msg AFR_STATUS` shows the command (`gear_state`) and where it is (`gear_position`), and lowered gear slows
the aircraft.

The plant's engines take about a second and a half to follow the thrust command, and burn extra fuel above 90 % with
the afterburner commanded. The electrical consumption rises while the cabin is being regulated and the gear is
moving. About three in ten of the other aircraft answer IFF as friendly and one in ten as neutral.

`--hold name=value,...` freezes quantities (`heading=0,speed=450` is the demo's, so the SAR's ground stays abeam).

```
fmofp> do surface ELEVATOR 10
fmofp> do surface ELEVATOR 0
fmofp> do surface AILERONS 10
```

The first pitches the nose up at 6 deg/s; the second stops the pitch where it is (the aircraft keeps climbing); the
third rolls right.

## 10.2 Flight control computer (FCS, RT 5)

Ground collision avoidance (GCAS: PULL UP, SINK RATE, TERRAIN under 500 ft of clearance from the terrain-following
radar, ALT LOW) and the performance monitor's envelope (g 9, AoA 25, roll 60, pitch 45, vertical speed 6000 ft/min),
published as `FCS_GCAS_ALERTS` and `FCS_PERF_STATUS`; the surface commands (`FCS_SURFACE_CMD`: AILERONS, ELEVATOR,
RUDDER, FLAPS, SPOILERS, percent of travel) held in `FCS_SURFACE_STATUS`, which the plant flies. DEGRADED when its
sensors go stale.

## 10.3 Navigation (RT 7)

The GPS solution from the plant's pseudoranges (weighted least squares from a closed-form start, WGS-84) fused with
dead reckoning, `NAV_SOLUTION` at 10 Hz. Home is 0 N 0 E, where the constellation gives a good fix.

## 10.4 Flight management system (FMS, RT 12)

The flight-mode profiles (NORMAL, COMBAT, STEALTH, TRAINING, EMERGENCY, each with its g, AoA and engine power limits),
attitude envelope limiting with its warnings, the thrust lever and gear, the autopilot targets, the maneuvers (BREAK
LEFT and RIGHT, DEFENSIVE SPLIT-S, MAXIMUM CLIMB, DIVE; BARREL_ROLL is not implemented, as in the Python), Mach, the
energy state and the energy maneuverability metrics. `FMS_FLIGHT_DATA` (broadcast) is what every display reads.

```
fmofp> do flight-mode COMBAT
fmofp> do autopilot altitude=12000 heading=90
fmofp> do maneuver DIVE 30
fmofp> send FMS_CONTROL_CMD gear_present=1 gear=DOWN
```

### The autopilot

Giving a target engages it; the autopilot then flies it:

| Target | How it is flown |
|---|---|
| `heading` (deg true) | ailerons: the shortest turn, banking at most 30 deg |
| `altitude` (ft) | elevator: climbs or descends at up to 3000 ft/min, or at `vertical_speed` when that is given too, and levels off |
| `vertical_speed` (ft/min) | elevator: held, when given without an altitude (the altitude is then released) |
| `airspeed` (kt) | the engine computer's autothrottle |

```
fmofp> do autopilot heading=90 altitude=12000 airspeed=420
fmofp> do autopilot heading=0 disengage=1
fmofp> do autopilot disengage=1
```

`disengage=1` releases the targets named, or all of them when none is named; a released axis returns to level.
While the autopilot steers, `do surface AILERON` (heading) or `do surface ELEVATOR` (altitude, vertical speed) is
refused: release it first. `msg FMS_NAV_UPDATE_STATUS` shows the targets and which are engaged. It needs the flight
dynamics model, which the demo flies; with `--walk` the aircraft ignores its surfaces.

### Following the flight plan

The autopilot can fly the mission computer's route, waypoint to waypoint:

```
fmofp> send MSN_CMD command=ADD_WAYPOINT latitude=0.2 longitude=0.0 altitude=12000
fmofp> send MSN_CMD command=ADD_WAYPOINT latitude=0.2 longitude=0.3 altitude=15000
fmofp> do autopilot route=1
fmofp> msg MSN_STATUS
fmofp> do autopilot route=1 disengage=1
```

It flies the leg to the active waypoint, closing on it at up to 45 degrees when off it (straight at the waypoint
when close, or when it has no leg yet), and flies that waypoint's altitude (a waypoint with altitude 0, and the
waypoint a designated target inserts, leave the altitude alone). A waypoint is passed when the aircraft comes within
0.5 nm of it, or passes abeam of it within its turn radius (about 5 nm at 450 kt), so it never circles one. A waypoint
added without `fly_over=1` is left early, so the turn ends on the next leg; scenario and target waypoints are flown
over.

`route=1` is refused when no waypoint lies ahead or the mission computer has no valid position. A `heading=`, or an
attitude command in roll or yaw, ends route following; an `altitude=`, `vertical_speed=` or pitch command takes over the
height and leaves the steering. At the end of the route the aircraft holds the last heading and altitude.
`msg FMS_NAV_UPDATE_STATUS` shows `route_engaged` and the targets in force. As with the autopilot, this needs the flight
dynamics model.

### Attitude commands and maneuvers

An attitude command or a maneuver is flown, and held until it is released:

| Held | Flown with |
|---|---|
| `roll` (deg) | ailerons; `roll_rate` limits how fast |
| `pitch` (deg) | elevator; `pitch_rate` limits how fast |
| `yaw` (deg true) | rudder; `yaw_rate` limits how fast, and alone is a turn rate held |

```
fmofp> do attitude roll=-20 pitch=5
fmofp> do maneuver BREAK_RIGHT
fmofp> do attitude roll=0 pitch=0
fmofp> do attitude disengage=1
```

The flight mode's envelope limits what is held, and a tighter mode selected later limits it again. A command names only
some axes; the others keep what they hold. A `roll_rate` or `pitch_rate` with no angle rolls or pitches to the mode's
limit at that rate. Naming `roll` also ends a maneuver's turn rate. `disengage=1` releases the axes named, or all; a
released axis returns to level: the flight surfaces terminal levels the wings and nose when nothing commands them
(and puts those surfaces to neutral when it no longer hears the attitude).

The last command owns an axis: an attitude command releases the autopilot's heading (roll or yaw) or altitude and
vertical speed (pitch), and an autopilot target releases the held attitude the same way. A held surface refuses
`do surface`.

A maneuver is a held attitude, not an aerobatic sequence: DEFENSIVE_SPLIT_S rolls and lowers the nose only as far as
the flight mode allows. Nothing recovers from a held dive: the ground collision alerts warn, and the flight model
limits pitch to -15..+25 degrees. `msg FMS_ATTITUDE_STATUS` shows what is held. As with the autopilot, this needs the
flight dynamics model.

### The flight surfaces (RT 21)

The surfaces terminal moves the ten surfaces at their own rates to what the flight control computer asks, and the
flight model flies the positions they actually have. An aileron or elevator that nothing commands levels the aircraft.

```
fmofp> do surface ELEVATOR 3
fmofp> do surface ELEVATOR 0
fmofp> send FSF_CMD command=SET_TRIM axis=PITCH value=2
fmofp> send FSF_CMD command=SET_FLAPS value=15
fmofp> msg FSF_POSITIONS
```

Trim (degrees, up to 10) is added to the surfaces: nose-up, right roll or right yaw for a positive value. Flaps and the
speedbrake follow whichever of `FSF_CMD` and the flight control computer asks for more, and slow the aircraft.

## 10.5 Engine management and fuel (RT 3)

The autothrottle (PI), thrust asymmetry, the three tanks with the centre tank's top-up policy, transfers, low, critical
and leak monitoring; the thrust command goes to the plant's engines. `ENG_CMD` commands include
AUTOTHROTTLE_ENGAGE (with a target airspeed), AUTOTHROTTLE_DISENGAGE, SET_THRUST (one engine or both), FUEL_TRANSFER.
An autopilot airspeed target engages the autothrottle, and releasing it disengages it.

## 10.6 Mission computer (RT 6)

The route (waypoints reached within 0.5 nm, the estimated times enroute), targeting (designate, acquire, engage,
assess), the order of battle, threat deviation of the route, the mission phase (PLANNING, INGRESS, OBJECTIVE, EGRESS,
COMPLETE), and since unit 37 the **briefing**: objectives, rules of engagement and intelligence (up to eight of each,
counted in `MSN_STATUS`).

```
fmofp> send MSN_CMD command=SET_PHASE phase=INGRESS
fmofp> do objective Destroy the bridge
fmofp> do roe Weapons tight
fmofp> do intel threat SAM site north
```

**The radars follow the phase** (unit 37): INGRESS, OBJECTIVE and EGRESS put the five radars en route (weather
SURVEILLANCE, terrain-following TERRAIN_FOLLOWING, targeting TARGET_SEARCH, SAR STRIPMAP, AEWC AEWC_SEARCH); COMPLETE
leaves weather and terrain-following and stands the others by; PLANNING changes nothing. The radars are reconfigured
only when the configuration changes, so an operator's command since then stands.

## 10.7 The other partitions

| RT | Partition | What it decides | Commands (examples) |
|---|---|---|---|
| 1 | Avionics | LRU health from the controller's bus-health report, power-on, periodic and initiated built-in tests, fitness, software configuration | `AVN_CMD` FORCE_FAULT, CLEAR_FAULT, RUN_INITIATED_BIT |
| 2 | Communications | radio active above 20 % field, satcom connected when a satellite is in view, the data link | `COM_CMD` SET_RADIO_FREQUENCY, ACQUIRE_SATELLITE, DATALINK_SEND |
| 4 | Environmental control | regulates the cabin's temperature and pressure, flags readings out of limits, the oxygen generator | `ECS_CMD` SET_OXYGEN_RATE |
| 8 | Power management | batteries, the generator, emergency power, cooling, HVAC | `PWR_CMD` SET_GENERATOR_OUTPUT, GENERATOR_AUTO, EMERGENCY_POWER_ON |
| 10 | Sensor management | six sensors' states and health, the sensor fusion's contacts | `SNS_CMD` ACTIVATE, DEACTIVATE (sensor=LIDAR, ...) |
| 19 | Hydraulics | the primary system's pressure against its thresholds, the backup | `HYD_CMD` ACTIVATE_BACKUP |
| 20 | Airframe | the gauges against their limits (wing root 1500 and fuselage 900 microstrain, leading edge -60 to 120 C), the landing gear | `AFR_CMD` |
| 21 | Flight surfaces | ten surfaces moving toward their commands at their rates; flaps, speedbrake, rudder, trim | `FSF_CMD` SET_FLAPS, SET_SPEEDBRAKE |
| 22 | Defensive systems | the radar warning receiver's contacts, flares and chaff, the automatic flare salvo, ECM | `DEF_CMD` DISPENSE_CHAFF, DISPENSE_FLARES, SET_ECM_MODE, INJECT_THREAT |
| 23 | Flight data monitoring | the flight data recorder's ring, the cards | `FDM_CMD` EJECT_STORAGE, DUMP (the prompt's `fdr`) |
| 26 | Crew alerting | the EICAS's alert list (chapter 8) | `CAS_MODE_CMD` |
| 28 | Stores management | the weapon stations (chapter 8) | `SMS_CMD` |

Since ICD v1.36 the surfaces terminal is in the loop (see the flight surfaces above).

## 10.8 Tests

Each partition has gtests (`ofp/tests/<name>_test.cpp`), an oracle test against the frozen Python
(`fmofp_bus/tests/test_<name>_oracle.py`, through its stdin tool `fmofp_<name>_tool`) and an end-to-end test on the
real bus (`test_<name>_e2e.py`). `test_plant_dynamics.py` holds the flight dynamics to the frozen class;
`test_mission_briefing.py` holds unit 37. From the prompt: `test fms`, `test fcs`, `test nav`, `test engine`,
`test mission`, `test defensive`, `test systems`.
